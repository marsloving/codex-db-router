//! A connection belongs to one blocking task. SQLite enforces authorization during preparation.
use anyhow::{Context, Result, bail, ensure};
use libsqlite3_sys as ffi;
use serde_json::{Value, json};
use std::collections::BTreeSet;
use std::ffi::{CStr, CString, c_char, c_int, c_void};
use std::path::Path;
use std::ptr;
use std::time::{Duration, Instant};

struct Connection {
    raw: *mut ffi::sqlite3,
    policy: Option<Box<Policy>>,
    deadline: Option<Box<Instant>>,
}
impl Drop for Connection {
    fn drop(&mut self) {
        // SAFETY: this connection is used by one thread; statements are dropped before it.
        unsafe {
            ffi::sqlite3_set_authorizer(self.raw, None, ptr::null_mut());
            ffi::sqlite3_progress_handler(self.raw, 0, None, ptr::null_mut());
            ffi::sqlite3_close(self.raw);
        }
    }
}
struct Statement(*mut ffi::sqlite3_stmt);
impl Drop for Statement {
    fn drop(&mut self) {
        unsafe {
            ffi::sqlite3_finalize(self.0);
        }
    }
}
struct Policy {
    allowed: BTreeSet<String>,
}
fn ctext(p: *const c_char) -> String {
    if p.is_null() {
        String::new()
    } else {
        // SAFETY: SQLite supplies NUL-terminated strings valid for this callback.
        unsafe { CStr::from_ptr(p) }.to_string_lossy().into_owned()
    }
}
unsafe extern "C" fn authorize(
    data: *mut c_void,
    action: c_int,
    first: *const c_char,
    second: *const c_char,
    database: *const c_char,
    _trigger: *const c_char,
) -> c_int {
    // SAFETY: Connection owns Policy for the entire callback registration lifetime.
    let policy = unsafe { &*data.cast::<Policy>() };
    let allowed = match action {
        ffi::SQLITE_SELECT | ffi::SQLITE_RECURSIVE => true,
        ffi::SQLITE_READ => {
            policy
                .allowed
                .contains(&format!("{}.{}", ctext(database), ctext(first)))
        }
        ffi::SQLITE_FUNCTION => matches!(
            ctext(second).to_ascii_lowercase().as_str(),
            "sum"
                | "count"
                | "avg"
                | "min"
                | "max"
                | "total"
                | "coalesce"
                | "ifnull"
                | "nullif"
                | "abs"
                | "round"
                | "lower"
                | "upper"
                | "length"
                | "substr"
                | "substring"
                | "trim"
                | "ltrim"
                | "rtrim"
                | "replace"
                | "instr"
                | "like"
                | "glob"
                | "date"
                | "datetime"
                | "time"
                | "strftime"
                | "julianday"
                | "unixepoch"
                | "timediff"
                | "printf"
                | "format"
                | "typeof"
                | "iif"
                | "row_number"
                | "rank"
                | "dense_rank"
                | "lag"
                | "lead"
                | "ntile"
                | "first_value"
                | "last_value"
                | "nth_value"
                | "group_concat"
                | "string_agg"
                | "ceil"
                | "floor"
                | "pow"
                | "power"
                | "sqrt"
                | "mod"
                | "sign"
                | "json_extract"
                | "json_array"
                | "json_object"
                | "json_valid"
                | "json_type"
                | "json_array_length"
        ),
        _ => false,
    };
    if allowed {
        ffi::SQLITE_OK
    } else {
        ffi::SQLITE_DENY
    }
}
unsafe extern "C" fn progress(data: *mut c_void) -> c_int {
    // SAFETY: Connection owns the deadline for the registration lifetime.
    i32::from(Instant::now() >= *unsafe { &*data.cast::<Instant>() })
}
impl Connection {
    fn error(&self) -> anyhow::Error {
        anyhow::anyhow!(ctext(unsafe { ffi::sqlite3_errmsg(self.raw) }))
    }
    fn check(&self, code: c_int) -> Result<()> {
        if code == ffi::SQLITE_OK {
            Ok(())
        } else {
            Err(self.error())
        }
    }
    fn open() -> Result<Self> {
        let mut raw = ptr::null_mut();
        // SAFETY: fixed NUL-terminated name and valid out-pointer; no handle crosses threads.
        let code = unsafe {
            ffi::sqlite3_open_v2(
                c":memory:".as_ptr(),
                &mut raw,
                ffi::SQLITE_OPEN_READWRITE
                    | ffi::SQLITE_OPEN_CREATE
                    | ffi::SQLITE_OPEN_URI
                    | ffi::SQLITE_OPEN_NOMUTEX,
                ptr::null(),
            )
        };
        ensure!(!raw.is_null(), "SQLite allocation failed");
        let connection = Self {
            raw,
            policy: None,
            deadline: None,
        };
        connection.check(code)?;
        unsafe {
            ffi::sqlite3_enable_load_extension(raw, 0);
            ffi::sqlite3_limit(raw, ffi::SQLITE_LIMIT_SQL_LENGTH, 65536);
            ffi::sqlite3_limit(raw, ffi::SQLITE_LIMIT_LENGTH, 262144);
            ffi::sqlite3_limit(raw, ffi::SQLITE_LIMIT_COLUMN, 512);
            ffi::sqlite3_busy_timeout(raw, 100);
        }
        Ok(connection)
    }
    fn prepare(&self, sql: &CString) -> Result<Statement> {
        let mut statement = ptr::null_mut();
        let mut tail = ptr::null();
        // SAFETY: SQL lives through both prepares and SQLite owns returned statement pointers.
        let code = unsafe {
            ffi::sqlite3_prepare_v2(self.raw, sql.as_ptr(), -1, &mut statement, &mut tail)
        };
        let statement = Statement(statement);
        self.check(code)?;
        ensure!(!statement.0.is_null(), "SQL must contain one statement");
        if !tail.is_null() {
            let mut extra = ptr::null_mut();
            let code =
                unsafe { ffi::sqlite3_prepare_v2(self.raw, tail, -1, &mut extra, ptr::null_mut()) };
            let extra = Statement(extra);
            self.check(code)?;
            ensure!(extra.0.is_null(), "exactly one SQL statement is permitted");
        }
        Ok(statement)
    }
    fn attach(&self, dir: &Path, db: &str) -> Result<()> {
        ensure!(
            db.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'_'),
            "invalid database name"
        );
        let path = dir
            .join(format!("{db}.sqlite"))
            .canonicalize()
            .context("database file missing")?;
        let parent = dir.canonicalize()?;
        ensure!(
            path.parent() == Some(parent.as_path()),
            "database path escapes configured directory"
        );
        let mut uri = url::Url::from_file_path(path)
            .map_err(|_| anyhow::anyhow!("database path must be absolute"))?;
        uri.set_query(Some("mode=ro"));
        let sql = CString::new(format!("ATTACH DATABASE ? AS \"{db}\""))?;
        let statement = self.prepare(&sql)?;
        self.bind(&statement, &[json!(uri.to_string())])?;
        if unsafe { ffi::sqlite3_step(statement.0) } != ffi::SQLITE_DONE {
            return Err(self.error());
        }
        Ok(())
    }
    fn bind(&self, statement: &Statement, parameters: &[Value]) -> Result<()> {
        ensure!(
            unsafe { ffi::sqlite3_bind_parameter_count(statement.0) } as usize == parameters.len(),
            "SQL parameter count mismatch"
        );
        for (index, value) in parameters.iter().enumerate() {
            let index = (index + 1) as c_int;
            // SAFETY: SQLite copies text immediately using SQLITE_TRANSIENT.
            let code = unsafe {
                match value {
                    Value::Null => ffi::sqlite3_bind_null(statement.0, index),
                    Value::Bool(b) => ffi::sqlite3_bind_int64(statement.0, index, i64::from(*b)),
                    Value::Number(n) if n.is_i64() => ffi::sqlite3_bind_int64(
                        statement.0,
                        index,
                        n.as_i64().context("invalid integer")?,
                    ),
                    Value::Number(n) if n.is_f64() => ffi::sqlite3_bind_double(
                        statement.0,
                        index,
                        n.as_f64().context("invalid float")?,
                    ),
                    Value::String(s) if s.len() <= 65536 => ffi::sqlite3_bind_text(
                        statement.0,
                        index,
                        s.as_ptr().cast(),
                        s.len() as c_int,
                        ffi::SQLITE_TRANSIENT(),
                    ),
                    _ => bail!("unsupported or oversized SQL parameter"),
                }
            };
            self.check(code)?;
        }
        Ok(())
    }
    fn restrict(&mut self, allowed: BTreeSet<String>, timeout: Duration) -> Result<()> {
        self.policy = Some(Box::new(Policy { allowed }));
        self.deadline = Some(Box::new(Instant::now() + timeout));
        let policy = self.policy.as_mut().context("policy missing")?.as_mut() as *mut Policy;
        let deadline = self.deadline.as_mut().context("deadline missing")?.as_mut() as *mut Instant;
        // SAFETY: owned boxes retain stable addresses until callbacks are unregistered in Drop.
        unsafe {
            self.check(ffi::sqlite3_set_authorizer(
                self.raw,
                Some(authorize),
                policy.cast(),
            ))?;
            ffi::sqlite3_progress_handler(self.raw, 1000, Some(progress), deadline.cast());
        }
        Ok(())
    }
}

pub fn query(
    dir: &Path,
    allowed: BTreeSet<String>,
    sql: &str,
    parameters: &[Value],
    timeout: Duration,
    max_rows: usize,
    max_bytes: usize,
) -> Result<Value> {
    ensure!(max_bytes >= 256, "tool output budget too small");
    ensure!(sql.len() <= 65536, "SQL exceeds byte limit");
    ensure!(!allowed.is_empty(), "no tables authorized for this turn");
    let start = Instant::now();
    let mut connection = Connection::open()?;
    let databases: BTreeSet<_> = allowed
        .iter()
        .filter_map(|t| t.split_once('.').map(|(db, _)| db.to_string()))
        .collect();
    for db in databases {
        connection.attach(dir, &db)?;
    }
    connection.restrict(allowed, timeout)?;
    let sql = CString::new(sql).context("SQL contains NUL")?;
    let statement = connection.prepare(&sql)?;
    ensure!(
        unsafe { ffi::sqlite3_stmt_readonly(statement.0) } != 0,
        "only read-only SQL is permitted"
    );
    connection.bind(&statement, parameters)?;
    let count = unsafe { ffi::sqlite3_column_count(statement.0) };
    ensure!(count > 0, "query must return columns");
    let columns: Vec<_> = (0..count)
        .map(|i| ctext(unsafe { ffi::sqlite3_column_name(statement.0, i) }))
        .collect();
    let mut rows: Vec<Vec<Value>> = Vec::new();
    let mut truncated = false;
    loop {
        let code = unsafe { ffi::sqlite3_step(statement.0) };
        if code == ffi::SQLITE_DONE {
            break;
        }
        if code != ffi::SQLITE_ROW {
            return Err(connection.error());
        }
        if rows.len() >= max_rows {
            truncated = true;
            break;
        }
        let mut row = Vec::new();
        for i in 0..count {
            // SAFETY: row and column pointers remain valid until the next sqlite3_step.
            let value = unsafe {
                match ffi::sqlite3_column_type(statement.0, i) {
                    ffi::SQLITE_NULL => Value::Null,
                    ffi::SQLITE_INTEGER => json!(ffi::sqlite3_column_int64(statement.0, i)),
                    ffi::SQLITE_FLOAT => {
                        let v = ffi::sqlite3_column_double(statement.0, i);
                        ensure!(v.is_finite(), "non-finite numeric result");
                        json!(v)
                    }
                    ffi::SQLITE_TEXT => {
                        let len = ffi::sqlite3_column_bytes(statement.0, i) as usize;
                        ensure!(len <= max_bytes, "cell exceeds output budget");
                        let ptr = ffi::sqlite3_column_text(statement.0, i);
                        ensure!(!ptr.is_null(), "SQLite text allocation failed");
                        json!(
                            std::str::from_utf8(std::slice::from_raw_parts(ptr, len))
                                .context("invalid UTF-8 result")?
                        )
                    }
                    _ => bail!("binary results are not supported"),
                }
            };
            row.push(value);
        }
        rows.push(row);
        let probe = json!({"columns":columns,"rows":rows,"row_count":rows.len(),"truncated":false,"elapsed_ms":0});
        if serde_json::to_vec(&probe)?.len() + 32 > max_bytes {
            rows.pop();
            truncated = true;
            break;
        }
    }
    let output = json!({"columns":columns,"rows":rows,"row_count":rows.len(),"truncated":truncated,"elapsed_ms":start.elapsed().as_millis() as u64});
    ensure!(
        serde_json::to_vec(&output)?.len() <= max_bytes,
        "result header exceeds output budget"
    );
    Ok(output)
}
