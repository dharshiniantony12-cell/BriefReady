import json
import os
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from pydantic import ValidationError

from schemas import AnalysisResponse, ReplyUpdateResponse
from validator import analyze_request, process_client_reply, verify_response


load_dotenv()
app = Flask(__name__)


def call_llm(request_text: str):
    api_key = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.getenv("LLM_MODEL", "gpt-4o-mini")

    try:
        import requests

        system_prompt = """You convert a client project request into a strict JSON analysis.
Never invent facts. Extract only explicitly stated details.
For each item, status must be Confirmed, Unclear, or Missing.
Confirmed items require an exact character-for-character quote from the request.
Unclear items require an exact quote for the vague/conflicting wording.
Missing items must have quote null.
Generate 4-7 prioritized questions for the highest-risk Unclear and Missing items.
Return a JSON object only, with these top-level fields:
original_text, items, draft_brief, deliverables, questions, conflicts.
Detect contradictory features and scope/timeline/budget clashes. Include exact quotes from both sides in each conflict.
For example, flag a custom platform paired with a very low budget or tomorrow's deadline, and a single landing page paired with a blog/store/member portal. Never silently resolve a conflict.
Check project-type gaps: Website (CMS/editing access and hosting); Web App (roles, hosting and deployment); Mobile App (iOS/Android targets and store accounts); E-Commerce (payment provider, checkout, shipping and fulfilment).
Each item needs id, category, summary, status, quote, quote_verified (use false initially), reason.
draft_brief needs project_title, project_type, overview, confirmed_scope, timeline, budget, content_responsibility, definition_of_done, responsive_requirements, design_preferences.
deliverables needs id, task, completed.
questions needs id, priority, related_item_id, question.
Use project_title "Untitled Project" when not stated. Use "To be confirmed" for unresolved brief fields."""

        response = requests.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": request_text},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.1,
            },
            timeout=float(os.getenv("LLM_TIMEOUT_SECONDS", "30")),
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        return json.loads(content)
    except Exception as exc:
        app.logger.warning("LLM analysis failed; using deterministic fallback: %s", exc)
        return None


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/analyze")
def api_analyze():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be JSON."}), 400

    request_text = payload.get("request_text")
    if not isinstance(request_text, str) or not request_text.strip():
        return jsonify({"error": "request_text must be a non-empty string."}), 400
    if len(request_text) > 20000:
        return jsonify({"error": "request_text must be 20,000 characters or fewer."}), 400

    llm_data = call_llm(request_text.strip())
    try:
        if llm_data:
            response = AnalysisResponse.model_validate(llm_data)
        else:
            response = AnalysisResponse(**analyze_request(request_text.strip()))
        response = verify_response(response, request_text.strip())
        return jsonify(response.model_dump())
    except ValidationError:
        app.logger.exception("LLM response failed schema validation")
        response = AnalysisResponse(**analyze_request(request_text.strip()))
        response = verify_response(response, request_text.strip())
        return jsonify(response.model_dump())


@app.post("/api/update-from-reply")
def api_update_from_reply():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be JSON."}), 400
    original_request = payload.get("original_request")
    current_brief = payload.get("current_brief")
    current_items = payload.get("current_items")
    client_reply = payload.get("client_reply")
    if not isinstance(original_request, str) or not original_request.strip():
        return jsonify({"error": "original_request must be a non-empty string."}), 400
    if not isinstance(client_reply, str) or not client_reply.strip():
        return jsonify({"error": "client_reply must be a non-empty string."}), 400
    if len(client_reply) > 20000 or len(original_request) > 20000:
        return jsonify({"error": "Requests must be 20,000 characters or fewer."}), 400
    if not isinstance(current_brief, dict) or not isinstance(current_items, list):
        return jsonify({"error": "current_brief and current_items must be provided."}), 400
    try:
        result = process_client_reply(
            current_brief, current_items, client_reply, original_request=original_request.strip()
        )
        validated = ReplyUpdateResponse.model_validate(result.model_dump())
        app.logger.info(
            "Client reply processed: %d proposals, %d new deliverables, %d unresolved requirements",
            len(validated.proposals), len(validated.new_deliverables), len(validated.still_unresolved),
        )
        app.logger.debug(
            "Client reply proposal targets: %s",
            [proposal.target_field for proposal in validated.proposals],
        )
        return jsonify(validated.model_dump())
    except ValidationError:
        app.logger.exception("Reply proposal failed schema validation")
        return jsonify({"error": "Could not validate reply update proposals."}), 502


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=os.getenv("FLASK_DEBUG") == "1")
