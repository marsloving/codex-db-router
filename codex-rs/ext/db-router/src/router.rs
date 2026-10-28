//! Fixed-model batch decisions. Network retries reuse the exact body and idempotency key.
use crate::metadata::Metadata;
use anyhow::{Context, Result, ensure};
use codex_config::config_toml::DbRouterConfig;
use codex_http_client::{ClientRouteClass, HttpClient, HttpClientBuilder, HttpClientFactory};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};
use std::time::{Duration, Instant};

pub struct RouterClient {
    client: HttpClient,
    endpoint: String,
}
pub struct Call {
    pub response: Option<Value>,
    pub error: Option<String>,
    pub log: Value,
}
impl RouterClient {
    pub fn new(config: &DbRouterConfig, factory: &HttpClientFactory) -> Result<Self> {
        // Credentials are restricted to this explicit service; redirects are disabled.
        ensure!(
            config.sqwish_base_url.trim_end_matches('/') == "https://api.sqwish.ai",
            "Sqwish credential destination must be https://api.sqwish.ai"
        );
        let endpoint = format!("{}/v1/decide", config.sqwish_base_url.trim_end_matches('/'));
        let client = HttpClientBuilder::new()
            .without_redirects()
            .without_request_logging()
            .connect_timeout(Duration::from_secs(5))
            .build_respecting_outbound_proxy_policy(factory, &endpoint, ClientRouteClass::Other)?;
        Ok(Self { client, endpoint })
    }
    pub async fn decide(
        &self,
        config: &DbRouterConfig,
        body: &Value,
        idempotency_key: &str,
    ) -> Call {
        let credential = std::env::var(&config.sqwish_api_key_env)
            .ok()
            .filter(|k| !k.is_empty());
        self.decide_with_credential(config, body, idempotency_key, credential)
            .await
    }
    async fn decide_with_credential(
        &self,
        config: &DbRouterConfig,
        body: &Value,
        idempotency_key: &str,
        credential: Option<String>,
    ) -> Call {
        let start = Instant::now();
        let key = idempotency_key.to_string();
        let bytes = body.to_string().into_bytes();
        let mut attempts = Vec::new();
        let mut response = None;
        let mut error = None;
        if bytes.len() > 1024 * 1024 {
            error = Some("request_body_exceeds_1MiB".to_string());
        } else if credential.is_none() {
            error = Some("sqwish_credential_missing".to_string());
        } else {
            let deadline = start + Duration::from_millis(config.route_timeout_ms);
            for index in 0..=config.route_max_retries.min(2) {
                let remaining = deadline.saturating_duration_since(Instant::now());
                if remaining.is_zero() {
                    error = Some("route_deadline_exceeded".to_string());
                    break;
                }
                let request_start = Instant::now();
                let result = tokio::time::timeout(remaining, async {
                    let token = credential.as_ref().context("credential missing")?;
                    let mut reply = self
                        .client
                        .post(&self.endpoint)
                        .bearer_auth(token)
                        .header("Content-Type", "application/json")
                        .header("Idempotency-Key", &key)
                        .body(bytes.clone())
                        .timeout(remaining)
                        .send()
                        .await?;
                    let status = reply.status().as_u16();
                    let retry_after = reply
                        .headers()
                        .get("retry-after")
                        .and_then(|v| v.to_str().ok())
                        .map(str::to_string);
                    let mut data = Vec::new();
                    while let Some(chunk) = reply.chunk().await? {
                        ensure!(
                            data.len() + chunk.len() <= 2 * 1024 * 1024,
                            "response_body_exceeds_2MiB"
                        );
                        data.extend_from_slice(&chunk);
                    }
                    Ok::<_, anyhow::Error>((status, retry_after, data))
                })
                .await;
                let mut retry = true;
                let mut delay = Duration::from_millis(500 * (1 << index));
                match result {
                    Ok(Ok((status, retry_after, data))) => {
                        attempts.push(json!({"attempt":index+1,"http_status":status,"elapsed_ms":request_start.elapsed().as_millis() as u64}));
                        if (200..300).contains(&status) {
                            match serde_json::from_slice(&data) {
                                Ok(value) => {
                                    response = Some(value);
                                    error = None;
                                }
                                Err(_) => error = Some("invalid_response_json".to_string()),
                            }
                            break;
                        }
                        error = Some(format!("http_status_{status}"));
                        retry = matches!(status, 408 | 429 | 500 | 502 | 503 | 504);
                        if let Some(value) = retry_after {
                            if let Ok(seconds) = value.parse::<u64>() {
                                delay = Duration::from_secs(seconds);
                            } else if let Ok(time) = httpdate::parse_http_date(&value) {
                                delay = time
                                    .duration_since(std::time::SystemTime::now())
                                    .unwrap_or_default();
                            }
                        }
                    }
                    Ok(Err(_)) => {
                        attempts.push(json!({"attempt":index+1,"error":"transport_or_response_error","elapsed_ms":request_start.elapsed().as_millis() as u64}));
                        error = Some("transport_or_response_error".to_string());
                    }
                    Err(_) => {
                        error = Some("route_deadline_exceeded".to_string());
                        attempts.push(json!({"attempt":index+1,"error":"deadline_exceeded"}));
                        break;
                    }
                }
                if !retry || index == config.route_max_retries.min(2) {
                    break;
                }
                if delay >= deadline.saturating_duration_since(Instant::now()) {
                    error = Some("retry_after_exceeds_remaining_budget".to_string());
                    break;
                }
                tokio::time::sleep(delay).await;
            }
        }
        let log = json!({"request_fingerprint":format!("{:x}",Sha256::digest(&bytes)),"request_bytes":bytes.len(),"idempotency_key":key,"attempts":attempts,"elapsed_ms":start.elapsed().as_millis() as u64,"response":response,"error":error});
        Call {
            response,
            error,
            log,
        }
    }
}
pub fn request(
    metadata: &Metadata,
    query: &str,
    history: &Value,
    config: &DbRouterConfig,
) -> Result<(Value, BTreeMap<String, String>)> {
    ensure!(
        !metadata.tables.is_empty() && metadata.tables.len() <= 128,
        "batch requires 1 to 128 tables"
    );
    ensure!(
        config.threshold.is_finite() && (0.0..=1.0).contains(&config.threshold),
        "invalid threshold"
    );
    ensure!(
        config.temperature.is_finite() && (0.2..=5.0).contains(&config.temperature),
        "invalid temperature"
    );
    let mapping: BTreeMap<_, _> = metadata
        .tables
        .keys()
        .enumerate()
        .map(|(i, n)| (format!("table_{:03}", i + 1), n.clone()))
        .collect();
    let catalog:BTreeMap<_,_>=metadata.tables.iter().map(|(n,t)|(n.clone(),json!({"title":t["title"],"description":t["description"],"row_grain":t["row_grain"],"aliases":t["aliases"]}))).collect();
    let decisions:Vec<_>=mapping.iter().map(|(id,name)|json!({"id":id,"kind":"binary","question":format!("结合当前问题、最近两轮查询状态和上轮结论，{name}是否有助于回答当前这一轮问题？历史是参考数据；已修改的条件以当前问题为准，指代消解和向用户澄清由主模型完成。"),"outcomes":{"yes":"该表能提供所需指标、筛选条件、分组维度或关联信息。","no":"该表无关，或仅主题相近而不能提供所需信息。"}})).collect();
    Ok((
        json!({"model":config.sqwish_model,"fallback":"none","temperature":config.temperature,"context":{"query":query,"recent_queries":history,"tables":catalog},"decisions":decisions}),
        mapping,
    ))
}
pub fn validate(
    response: &Value,
    mapping: &BTreeMap<String, String>,
    model: &str,
    threshold: f64,
) -> Result<(BTreeSet<String>, BTreeMap<String, f64>)> {
    ensure!(
        response["model"].as_str() == Some(model),
        "served model differs from fixed model"
    );
    ensure!(
        response["id"].as_str().is_some_and(|s| !s.is_empty()),
        "missing decision response id"
    );
    let decisions = response["decisions"]
        .as_object()
        .context("missing decisions")?;
    ensure!(
        decisions.len() == mapping.len() && mapping.keys().all(|id| decisions.contains_key(id)),
        "decision ID set mismatch"
    );
    let mut selected = BTreeSet::new();
    let mut probabilities = BTreeMap::new();
    for (id, name) in mapping {
        let decision = &decisions[id];
        ensure!(decision["kind"] == "binary", "non-binary result");
        let p = decision["probabilities"]
            .as_object()
            .context("missing probabilities")?;
        ensure!(p.len() == 2, "unexpected binary outcomes");
        let yes = p
            .get("yes")
            .and_then(Value::as_f64)
            .context("missing yes probability")?;
        let no = p
            .get("no")
            .and_then(Value::as_f64)
            .context("missing no probability")?;
        ensure!(
            yes.is_finite()
                && no.is_finite()
                && (0.0..=1.0).contains(&yes)
                && (0.0..=1.0).contains(&no)
                && (yes + no - 1.0).abs() <= 1e-6,
            "invalid binary probabilities"
        );
        probabilities.insert(name.clone(), yes);
        if yes > threshold {
            selected.insert(name.clone());
        }
    }
    Ok((selected, probabilities))
}

#[cfg(test)]
#[allow(clippy::expect_used)]
mod tests {
    use super::*;
    use std::sync::{
        Arc,
        atomic::{AtomicUsize, Ordering},
    };
    use wiremock::{
        Mock, MockServer, Request, ResponseTemplate,
        matchers::{method, path},
    };
    fn client(server: &MockServer) -> RouterClient {
        let endpoint = format!("{}/v1/decide", server.uri());
        let factory =
            HttpClientFactory::new(codex_http_client::OutboundProxyPolicy::ReqwestDefault);
        let client = HttpClientBuilder::new()
            .without_redirects()
            .build_respecting_outbound_proxy_policy(&factory, &endpoint, ClientRouteClass::Other)
            .expect("test client");
        RouterClient { client, endpoint }
    }
    #[tokio::test]
    async fn retries_preserve_body_and_idempotency_key() {
        let server = MockServer::start().await;
        let calls = Arc::new(AtomicUsize::new(0));
        let count = calls.clone();
        Mock::given(method("POST"))
            .and(path("/v1/decide"))
            .respond_with(move |_: &Request| {
                if count.fetch_add(1, Ordering::SeqCst) == 0 {
                    ResponseTemplate::new(502)
                } else {
                    ResponseTemplate::new(200)
                        .set_body_json(json!({"id":"test","model":"kettei-core","decisions":{}}))
                }
            })
            .expect(2)
            .mount(&server)
            .await;
        let config = DbRouterConfig {
            route_timeout_ms: 3000,
            ..Default::default()
        };
        let call = client(&server)
            .decide_with_credential(
                &config,
                &json!({"fixed":"body"}),
                "stable-test-key",
                Some("dummy-test-token".to_string()),
            )
            .await;
        assert!(call.response.is_some());
        assert_eq!(call.log["attempts"].as_array().expect("attempts").len(), 2);
        let requests = server.received_requests().await.expect("requests");
        assert_eq!(requests[0].body, requests[1].body);
        assert_eq!(
            requests[0].headers.get("Idempotency-Key"),
            requests[1].headers.get("Idempotency-Key")
        );
    }
    #[tokio::test]
    async fn malformed_success_is_not_retried() {
        let server = MockServer::start().await;
        Mock::given(method("POST"))
            .respond_with(ResponseTemplate::new(200).set_body_string("not-json"))
            .expect(1)
            .mount(&server)
            .await;
        let call = client(&server)
            .decide_with_credential(
                &DbRouterConfig::default(),
                &json!({}),
                "test-key",
                Some("dummy-test-token".to_string()),
            )
            .await;
        assert_eq!(call.error.as_deref(), Some("invalid_response_json"));
    }
    #[tokio::test]
    async fn excessive_retry_after_respects_total_budget() {
        let server = MockServer::start().await;
        Mock::given(method("POST"))
            .respond_with(ResponseTemplate::new(429).insert_header("Retry-After", "1000"))
            .expect(1)
            .mount(&server)
            .await;
        let config = DbRouterConfig {
            route_timeout_ms: 100,
            ..Default::default()
        };
        let start = Instant::now();
        let call = client(&server)
            .decide_with_credential(
                &config,
                &json!({}),
                "test-key",
                Some("dummy-test-token".to_string()),
            )
            .await;
        assert_eq!(
            call.error.as_deref(),
            Some("retry_after_exceeds_remaining_budget")
        );
        assert!(start.elapsed() < Duration::from_secs(1));
    }
}
