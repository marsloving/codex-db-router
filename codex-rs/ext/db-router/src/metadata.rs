use anyhow::{Context, Result, bail, ensure};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};
use std::path::Path;

#[derive(Clone)]
pub struct Metadata {
    pub tables: BTreeMap<String, Value>,
    pub relationships: Vec<Value>,
    pub conventions: Value,
    pub version: String,
}
impl Metadata {
    pub fn load(path: &Path) -> Result<Self> {
        ensure!(path.is_absolute(), "metadata_path must be absolute");
        let bytes = std::fs::read(path).context("cannot load metadata")?;
        ensure!(
            bytes.len() <= 4 * 1024 * 1024,
            "metadata file exceeds 4 MiB"
        );
        let root: Value = serde_json::from_slice(&bytes)?;
        let databases = root["databases"]
            .as_object()
            .context("databases must be an object")?;
        let mut tables = BTreeMap::new();
        for (db, definition) in databases {
            ensure!(identifier(db), "invalid database identifier");
            for (name, table) in definition["tables"]
                .as_object()
                .context("tables must be an object")?
            {
                ensure!(identifier(name), "invalid table identifier");
                ensure!(
                    table["database"] == *db && table["name"] == *name,
                    "table identity mismatch"
                );
                let mut table = table.clone();
                let columns = table["columns"]
                    .as_object_mut()
                    .context("columns must be an object")?;
                ensure!(!columns.is_empty(), "table has no columns");
                for (name, column) in columns {
                    ensure!(
                        identifier(name) && column["name"] == *name,
                        "column identity mismatch"
                    );
                    column
                        .as_object_mut()
                        .context("invalid column")?
                        .remove("sample_values");
                }
                tables.insert(format!("{db}.{name}"), table);
            }
        }
        ensure!(!tables.is_empty(), "empty catalog");
        let relationships = root["relationships"]
            .as_array()
            .context("missing relationships")?
            .clone();
        for relation in &relationships {
            for side in ["child", "parent"] {
                let name = format!(
                    "{}.{}",
                    relation[format!("{side}_database")]
                        .as_str()
                        .context("invalid relationship")?,
                    relation[format!("{side}_table")]
                        .as_str()
                        .context("invalid relationship")?
                );
                let field = relation[format!("{side}_field")]
                    .as_str()
                    .context("missing relationship field")?;
                ensure!(
                    tables
                        .get(&name)
                        .is_some_and(|t| t["columns"].get(field).is_some()),
                    "unknown relationship endpoint"
                );
            }
        }
        Ok(Self {
            tables,
            relationships,
            conventions: root["conventions"].clone(),
            version: format!("{:x}", Sha256::digest(bytes)),
        })
    }
    pub fn all(&self) -> BTreeSet<String> {
        self.tables.keys().cloned().collect()
    }
    pub fn expand(&self, original: &BTreeSet<String>) -> Result<BTreeSet<String>> {
        ensure!(
            original.iter().all(|t| self.tables.contains_key(t)),
            "unknown candidate table"
        );
        let mut expanded = original.clone();
        for r in &self.relationships {
            let child = format!(
                "{}.{}",
                r["child_database"].as_str().context("child database")?,
                r["child_table"].as_str().context("child table")?
            );
            let parent = format!(
                "{}.{}",
                r["parent_database"].as_str().context("parent database")?,
                r["parent_table"].as_str().context("parent table")?
            );
            if original.contains(&child) {
                expanded.insert(parent.clone());
            }
            if original.contains(&parent) {
                expanded.insert(child);
            }
        }
        Ok(expanded)
    }
    pub fn render(&self, names: &BTreeSet<String>, max_bytes: usize) -> Result<String> {
        ensure!(
            names.iter().all(|n| self.tables.contains_key(n)),
            "unknown schema table"
        );
        let tables: BTreeMap<_, _> = self
            .tables
            .iter()
            .filter(|(n, _)| names.contains(*n))
            .collect();
        let relationships: Vec<_> = self
            .relationships
            .iter()
            .filter(|r| {
                let child = format!(
                    "{}.{}",
                    r["child_database"].as_str().unwrap_or(""),
                    r["child_table"].as_str().unwrap_or("")
                );
                let parent = format!(
                    "{}.{}",
                    r["parent_database"].as_str().unwrap_or(""),
                    r["parent_table"].as_str().unwrap_or("")
                );
                names.contains(&child) && names.contains(&parent)
            })
            .collect();
        let text = serde_json::to_string(
            &json!({"metadata_version":self.version,"tables":tables,"relationships":relationships,"business_rules":self.conventions}),
        )?;
        if text.len() > max_bytes {
            bail!("schema exceeds configured byte budget; no fields were truncated");
        }
        Ok(text)
    }
}
fn identifier(s: &str) -> bool {
    !s.is_empty()
        && s.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'_')
        && !s.as_bytes()[0].is_ascii_digit()
}
