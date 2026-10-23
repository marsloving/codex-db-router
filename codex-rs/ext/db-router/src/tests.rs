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
    let (body, mapping) = router::request(&meta, "2026年9月销售额", &config).expect("request");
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
            attempts: 0,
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
