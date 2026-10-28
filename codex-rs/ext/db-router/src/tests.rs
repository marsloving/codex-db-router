use super::*;
use std::path::PathBuf;
fn fixture() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../db-router/fixture")
        .canonicalize()
        .expect("fixture")
}
fn metadata() -> Metadata {
    Metadata::load(&fixture().join("full_schema_by_name.json")).expect("metadata")
}
fn query(sql: &str) -> Result<Value> {
    sql::query(
        &fixture(),
        metadata().all(),
        sql,
        &[],
        Duration::from_secs(2),
        1000,
        262144,
    )
}
#[test]
fn fixture_answers_and_metadata() {
    let meta = metadata();
    assert_eq!(meta.tables.len(), 60);
    let full = meta.render(&meta.all(), 262144).expect("schema");
    assert!(!full.contains("sample_values"));
    let cases: Vec<Value> =
        serde_json::from_slice(&std::fs::read(fixture().join("benchmark.json")).expect("cases"))
            .expect("JSON");
    for case in cases {
        let result = query(case["sql"].as_str().expect("SQL")).expect("reference query");
        assert_eq!(
            result["columns"], case["expected_columns"],
            "{}",
            case["id"]
        );
        assert_eq!(result["rows"], case["expected_rows"], "{}", case["id"]);
    }
}
#[test]
fn relations_only_expand_original_set() {
    let meta = metadata();
    let set = meta
        .expand(&BTreeSet::from(["crm_sales.orders".to_string()]))
        .expect("expand");
    assert_eq!(set.len(), 7);
    assert!(!set.contains("crm_sales.regions"));
    assert_eq!(
        set.iter()
            .map(|n| meta.tables[n]["columns"]
                .as_object()
                .expect("columns")
                .len())
            .sum::<usize>(),
        79
    );
    assert!(meta.render(&set, 100).is_err());
}
#[test]
fn writes_and_escape_hatches_are_rejected() {
    for text in [
        "DELETE FROM crm_sales.orders",
        "PRAGMA writable_schema=ON",
        "ATTACH DATABASE ':memory:' AS evil",
        "SELECT load_extension('evil')",
        "SELECT readfile('/etc/passwd')",
        "SELECT * FROM crm_sales.sqlite_master",
        "SELECT 1; SELECT 2",
        "CREATE TABLE evil(id)",
        "BEGIN",
        "VACUUM",
    ] {
        assert!(query(text).is_err(), "must reject: {text}");
    }
    let allowed = BTreeSet::from(["crm_sales.orders".to_string()]);
    assert!(
        sql::query(
            &fixture(),
            allowed,
            "SELECT * FROM crm_sales.customers",
            &[],
            Duration::from_secs(1),
            10,
            2048
        )
        .is_err()
    );
}
#[test]
fn parameters_ctes_limits_and_interrupt() {
    assert_eq!(
        query("WITH x AS (SELECT 1 AS n) SELECT n FROM x").expect("CTE")["rows"],
        json!([[1]])
    );
    let bound = sql::query(
        &fixture(),
        metadata().all(),
        "SELECT ? AS value",
        &[json!("含中文\0text")],
        Duration::from_secs(1),
        10,
        1024,
    )
    .expect("binding");
    assert_eq!(bound["rows"], json!([["含中文\0text"]]));
    let limited = sql::query(
        &fixture(),
        metadata().all(),
        "SELECT * FROM crm_sales.orders",
        &[],
        Duration::from_secs(1),
        2,
        2048,
    )
    .expect("limited");
    assert_eq!(limited["row_count"], 2);
    assert_eq!(limited["truncated"], true);
    let start = std::time::Instant::now();
    assert!(sql::query(&fixture(),metadata().all(),"WITH RECURSIVE n(x) AS (VALUES(1) UNION ALL SELECT x+1 FROM n WHERE x<1000000000) SELECT sum(x) FROM n",&[],Duration::from_millis(10),10,1024).is_err());
    assert!(start.elapsed() < Duration::from_secs(1));
}

#[test]
fn strict_probability_validation_and_stable_request() {
    let config = DbRouterConfig::default();
    let meta = metadata();
    let (body, mapping) =
        router::request(&meta, "2026年9月销售额", &json!([]), &config).expect("request");
    assert_eq!(body["decisions"].as_array().expect("decisions").len(), 60);
    assert_eq!(body["fallback"], "none");
    assert_eq!(body["temperature"], 1.0);
    assert!(body.to_string().len() < 1024 * 1024);
    assert!(!body.to_string().contains("expected_rows"));
    let small = BTreeMap::from([("table_001".to_string(), "crm_sales.orders".to_string())]);
    let mut response = json!({"id":"test_response","model":"kettei-core","decisions":{"table_001":{"kind":"binary","probabilities":{"yes":0.8,"no":0.2},"top":"no","p_top":0.99}}});
    assert!(
        router::validate(&response, &small, "kettei-core", 0.8)
            .expect("boundary")
            .0
            .is_empty()
    );
    response["decisions"]["table_001"]["probabilities"] =
        json!({"yes":0.80000000001,"no":0.19999999999});
    assert_eq!(
        router::validate(&response, &small, "kettei-core", 0.8)
            .expect("above")
            .0
            .len(),
        1
    );
    for probabilities in [
        json!({"yes":0.9}),
        json!({"yes":1.1,"no":-0.1}),
        json!({"yes":0.8,"no":0.1}),
        json!({"yes":"0.9","no":0.1}),
    ] {
        response["decisions"]["table_001"]["probabilities"] = probabilities;
        assert!(router::validate(&response, &small, "kettei-core", 0.8).is_err());
    }
    response["decisions"] = json!({});
    assert!(router::validate(&response, &small, "kettei-core", 0.8).is_err());
    assert_eq!(mapping.len(), 60);
}

#[test]
fn supplemental_schema_preserves_edges_to_existing_tables() {
    let metadata = metadata();
    let state = Arc::new(ThreadState::default());
    state.0.lock().expect("state").insert(
        "turn".to_string(),
        TurnState {
            allowed: BTreeSet::from(["crm_sales.customers".to_string()]),
            ..Default::default()
        },
    );
    let tool = DatabaseTool {
        config: DbRouterConfig::default(),
        metadata: Ok(metadata),
        state: state.clone(),
        schema: true,
    };
    assert!(
        tool.schema_result("turn", r#"{"tables":["crm_sales.regions"]}"#, 100)
            .is_err()
    );
    assert!(
        !state.0.lock().expect("state")["turn"]
            .allowed
            .contains("crm_sales.regions")
    );
    let output = tool
        .schema_result("turn", r#"{"tables":["crm_sales.regions"]}"#, 262144)
        .expect("schema");
    assert_eq!(output["tables"].as_object().expect("tables").len(), 1);
    assert!(
        output["relationships"]
            .as_array()
            .expect("relationships")
            .iter()
            .any(|rel| rel["child_table"] == "customers" && rel["parent_table"] == "regions")
    );
}

fn final_message(
    text: &str,
    phase: Option<codex_protocol::models::MessagePhase>,
) -> codex_protocol::items::AgentMessageItem {
    codex_protocol::items::AgentMessageItem {
        id: "message".to_string(),
        content: vec![codex_protocol::items::AgentMessageContent::Text {
            text: text.to_string(),
        }],
        phase,
        memory_citation: None,
        delivery: None,
        questions: None,
    }
}

#[test]
fn two_turn_history_is_bounded_and_keeps_only_latest_conclusion() {
    use codex_protocol::models::MessagePhase;
    let thread = ExtensionData::new("thread");
    for index in 0..3 {
        let turn = ExtensionData::new(format!("turn-{index}"));
        let memory = turn.get_or_init(TurnMemory::default);
        memory
            .begin(&format!("turn-{index}"), &format!("问题{index}"))
            .expect("begin");
        let state = thread.get_or_init(ThreadState::default);
        state.0.lock().expect("state").insert(format!("turn-{index}"), TurnState {
            last_query: Some(memory::query_snapshot(r#"{"sql":"SELECT 1","parameters":[]}"#, &json!({"columns":["n"],"row_count":1,"truncated":false,"rows":[["ROW_MUST_NOT_BE_SENT"]]}))),
            ..Default::default()
        });
        memory.observe(&final_message("我准备查询", Some(MessagePhase::Commentary)));
        memory.observe(&final_message(
            &format!(r#"{{"answer":"结论{index}","rows":[["ROW_MUST_NOT_BE_SENT"]]}}"#),
            Some(MessagePhase::FinalAnswer),
        ));
        memory.observe(&final_message("旧式无阶段消息不能覆盖明确结论", None));
        memory::finish(&thread, &turn, false).expect("finish");
        memory::finish(&thread, &turn, false).expect("duplicate finish");
        assert!(state.0.lock().expect("state").is_empty());
    }
    let history = thread
        .get_or_init(History::default)
        .context()
        .expect("history");
    assert_eq!(history.as_array().expect("array").len(), 2);
    assert_eq!(history[0]["question"]["text"], "问题1");
    assert!(history[0].get("final_conclusion").is_none());
    assert_eq!(history[1]["final_conclusion"]["text"], "结论2");
    assert!(!history.to_string().contains("ROW_MUST_NOT_BE_SENT"));
    assert!(!history.to_string().contains("我准备查询"));
    assert_eq!(
        ExtensionData::new("other-thread")
            .get_or_init(History::default)
            .context()
            .expect("new history"),
        json!([])
    );
    let (body, _) = router::request(
        &metadata(),
        "那华南呢",
        &history,
        &DbRouterConfig::default(),
    )
    .expect("request");
    assert_eq!(body["context"]["recent_queries"], history);
    assert_eq!(body["context"]["query"], "那华南呢");
    assert_eq!(body["decisions"].as_array().expect("decisions").len(), 60);
}

#[test]
fn aborted_failed_and_empty_queries_are_distinct_and_unicode_is_bounded() {
    let thread = ExtensionData::new("thread");
    let successful = ExtensionData::new("success");
    successful
        .get_or_init(TurnMemory::default)
        .begin("success", "查空结果")
        .expect("begin");
    let snapshot = memory::query_snapshot(
        r#"{"sql":"SELECT 1 WHERE 0"}"#,
        &json!({"columns":["n"],"rows":[],"row_count":0,"truncated":false}),
    );
    thread
        .get_or_init(ThreadState::default)
        .0
        .lock()
        .expect("state")
        .insert(
            "success".to_string(),
            TurnState {
                last_query: Some(snapshot),
                ..Default::default()
            },
        );
    memory::finish(&thread, &successful, false).expect("finish");
    let failed = ExtensionData::new("failed");
    failed
        .get_or_init(TurnMemory::default)
        .begin("failed", "错误查询")
        .expect("begin");
    thread
        .get_or_init(ThreadState::default)
        .0
        .lock()
        .expect("state")
        .insert(
            "failed".to_string(),
            TurnState {
                last_error: Some("SQL rejected".to_string()),
                ..Default::default()
            },
        );
    memory::finish(&thread, &failed, false).expect("finish");
    let before = thread
        .get_or_init(History::default)
        .context()
        .expect("history");
    assert_eq!(before[0]["status"], "query_succeeded");
    assert_eq!(before[0]["last_successful_query"]["row_count"], 0);
    assert_eq!(before[1]["status"], "query_failed");
    let aborted = ExtensionData::new("abort");
    aborted
        .get_or_init(TurnMemory::default)
        .begin("abort", "未完成")
        .expect("begin");
    memory::finish(&thread, &aborted, true).expect("abort");
    assert_eq!(
        before,
        thread
            .get_or_init(History::default)
            .context()
            .expect("history")
    );
    let long = "中文".repeat(5000);
    let args = json!({"sql":long,"parameters":[long]}).to_string();
    let bounded = memory::query_snapshot(
        &args,
        &json!({"columns":[],"row_count":0,"truncated":false}),
    );
    assert_eq!(bounded["sql"]["truncated"], true);
    assert_eq!(bounded["parameters_omitted"], true);
    assert!(bounded["parameters"].is_null());
}

#[tokio::test]
async fn successive_turns_prepare_context_and_reset_query_budget() {
    let config = DbRouterConfig {
        database_dir: fixture(),
        ..Default::default()
    };
    let extension = Extension {
        config: config.clone(),
        metadata: Ok(metadata()),
        router: Err("not used in baseline".to_string()),
    };
    let thread = ExtensionData::new("thread");
    let session = ExtensionData::new("session");
    let step = ExtensionData::new("step");
    for index in 0..3 {
        let id = format!("turn-{index}");
        let turn = ExtensionData::new(&id);
        let fragments = extension
            .contribute(
                TurnInputContext {
                    step_store: &step,
                    turn_id: id.clone(),
                    user_input: vec![UserInput::Text {
                        text: format!("问题{index}"),
                        text_elements: vec![],
                    }],
                    environments: vec![],
                },
                None,
                &session,
                &thread,
                &turn,
            )
            .await;
        assert_eq!(fragments.len(), 1);
        assert!(!format!("{:?}", fragments[0].body()).contains("DATABASE_CONTEXT_ERROR"));
        let tool = DatabaseTool {
            config: config.clone(),
            metadata: Ok(metadata()),
            state: thread.get_or_init(ThreadState::default),
            schema: false,
        };
        for _ in 0..3 {
            assert_eq!(
                tool.query_result(&id, r#"{"sql":"SELECT 1 AS n"}"#, 2048)
                    .await
                    .expect("query")["rows"],
                json!([[1]])
            );
        }
        assert!(
            tool.query_result(&id, r#"{"sql":"SELECT 1"}"#, 2048)
                .await
                .expect_err("limit")
                .to_string()
                .contains("query attempt limit")
        );
        memory::finish(&thread, &turn, false).expect("finish");
    }
}

#[test]
fn interactive_conclusion_omits_result_tables_and_code() {
    use codex_protocol::models::MessagePhase;
    let thread = ExtensionData::new("thread");
    let turn = ExtensionData::new("turn");
    let memory = turn.get_or_init(TurnMemory::default);
    memory.begin("turn", "查询客户").expect("begin");
    memory.observe(&final_message("查询完成，共30行。\n| 客户 | 金额 |\n|---|---|\n| ROW_SECRET | 100 |\n```sql\nSELECT ROW_SECRET;\n```\n金额单位为分。", Some(MessagePhase::FinalAnswer)));
    memory::finish(&thread, &turn, false).expect("finish");
    let history = thread
        .get_or_init(History::default)
        .context()
        .expect("history");
    assert!(!history.to_string().contains("ROW_SECRET"));
    assert!(
        history[0]["final_conclusion"]["text"]
            .as_str()
            .expect("conclusion")
            .contains("查询完成")
    );
}
