//! Bounded routing hints, not a second conversation or entity-resolution engine.
use super::ThreadState;
use anyhow::{Result, ensure};
use codex_extension_api::ExtensionData;
use codex_protocol::items::{AgentMessageContent, AgentMessageItem};
use codex_protocol::models::MessagePhase;
use serde_json::{Value, json};
use std::collections::VecDeque;
use std::sync::Mutex;

#[derive(Default)]
pub struct History(Mutex<VecDeque<Value>>);
impl History {
    pub fn context(&self) -> Result<Value> {
        let turns = self
            .0
            .lock()
            .map_err(|_| anyhow::anyhow!("routing history unavailable"))?;
        let last = turns.len().saturating_sub(1);
        Ok(Value::Array(
            turns
                .iter()
                .enumerate()
                .map(|(i, state)| {
                    let mut state = state.clone();
                    if i != last
                        && let Some(object) = state.as_object_mut()
                    {
                        object.remove("final_conclusion");
                    }
                    state
                })
                .collect(),
        ))
    }
}

#[derive(Default)]
pub struct TurnMemory(Mutex<Pending>);
#[derive(Default)]
struct Pending {
    turn_id: Option<String>,
    question: String,
    conclusion: Option<Value>,
    explicit_final: bool,
}
impl TurnMemory {
    pub fn begin(&self, id: &str, question: &str) -> Result<()> {
        let mut pending = self
            .0
            .lock()
            .map_err(|_| anyhow::anyhow!("turn memory unavailable"))?;
        ensure!(
            pending.turn_id.as_deref().is_none_or(|value| value == id),
            "turn memory identity mismatch"
        );
        pending.turn_id = Some(id.to_string());
        pending.question = question.to_string();
        Ok(())
    }
    pub fn observe(&self, message: &AgentMessageItem) {
        if matches!(
            message.phase,
            Some(MessagePhase::Commentary | MessagePhase::PartialAnswer)
        ) {
            return;
        }
        if let Ok(mut pending) = self.0.lock() {
            if pending.explicit_final && message.phase.is_none() {
                return;
            }
            let text = message
                .content
                .iter()
                .map(|content| match content {
                    AgentMessageContent::Text { text } => text.as_str(),
                })
                .collect::<Vec<_>>()
                .join("\n");
            // Automated runs return JSON: retain only the explanation, never rows or SQL duplicated there.
            let parsed = serde_json::from_str::<Value>(&text).ok();
            let conclusion = match parsed.as_ref() {
                Some(Value::Object(object)) => object.get("answer").and_then(Value::as_str),
                _ => None,
            };
            let plain = if parsed.is_none() {
                narrative_only(&text)
            } else {
                String::new()
            };
            let conclusion = conclusion.or_else(|| (!plain.is_empty()).then_some(plain.as_str()));
            pending.conclusion = conclusion.map(|value| text_value(value, 800));
            pending.explicit_final = message.phase == Some(MessagePhase::FinalAnswer);
        }
    }
}

// Keep explanatory prose from an interactive answer, not rendered result tables or fenced code.
fn narrative_only(text: &str) -> String {
    let mut fence = None;
    let mut lines = Vec::new();
    for line in text.lines() {
        let trimmed = line.trim();
        if trimmed.starts_with("```") || trimmed.starts_with("~~~") {
            let delimiter = &trimmed[..3];
            if fence == Some(delimiter) {
                fence = None;
            } else if fence.is_none() {
                fence = Some(delimiter);
            }
            continue;
        }
        if fence.is_some() || trimmed.contains('|') || trimmed.is_empty() {
            continue;
        }
        lines.push(trimmed);
    }
    lines.join("\n")
}

pub fn bounded(text: &str, max_chars: usize) -> String {
    text.chars().take(max_chars).collect()
}
fn text_value(text: &str, max_chars: usize) -> Value {
    json!({"text":bounded(text, max_chars),"truncated":text.chars().count() > max_chars})
}
pub fn query_snapshot(arguments: &str, result: &Value) -> Value {
    let args: Value = serde_json::from_str(arguments).unwrap_or(Value::Null);
    let parameters = args.get("parameters").cloned().unwrap_or_else(|| json!([]));
    let parameters_omitted = parameters.to_string().len() > 2048;
    let columns = result["columns"].as_array().map(|values| {
        values
            .iter()
            .take(32)
            .map(|v| text_value(v.as_str().unwrap_or(""), 128))
            .collect::<Vec<_>>()
    });
    json!({
        "sql":text_value(args["sql"].as_str().unwrap_or(""), 4096),
        "parameters":if parameters_omitted { Value::Null } else { parameters },
        "parameters_omitted":parameters_omitted,
        "columns":columns,
        "columns_truncated":result["columns"].as_array().is_some_and(|v|v.len()>32),
        "row_count":result["row_count"],
        "result_truncated":result["truncated"],
        "result_rows_included":false,
    })
}
pub fn finish(
    thread_store: &ExtensionData,
    turn_store: &ExtensionData,
    aborted: bool,
) -> Result<()> {
    let memory = turn_store.get_or_init(TurnMemory::default);
    let pending = {
        let mut pending = memory
            .0
            .lock()
            .map_err(|_| anyhow::anyhow!("turn memory unavailable"))?;
        std::mem::take(&mut *pending)
    };
    let Some(id) = pending.turn_id else {
        return Ok(());
    };
    let state = thread_store
        .get_or_init(ThreadState::default)
        .0
        .lock()
        .map_err(|_| anyhow::anyhow!("thread state unavailable"))?
        .remove(&id);
    if aborted {
        return Ok(());
    }
    let status = match state.as_ref() {
        Some(state) if state.last_query.is_some() => "query_succeeded",
        Some(state) if state.last_error.is_some() => "query_failed",
        Some(_) => "no_query",
        None => "context_unavailable",
    };
    let snapshot = json!({
        "turn_id":id,
        "question":text_value(&pending.question, 1024),
        "status":status,
        "last_successful_query":state.as_ref().and_then(|s|s.last_query.as_ref()),
        "last_query_error":state.as_ref().and_then(|s|s.last_error.as_ref()),
        "final_conclusion":pending.conclusion,
    });
    let history = thread_store.get_or_init(History::default);
    let mut turns = history
        .0
        .lock()
        .map_err(|_| anyhow::anyhow!("routing history unavailable"))?;
    turns.push_back(snapshot);
    while turns.len() > 2 {
        turns.pop_front();
    }
    Ok(())
}
