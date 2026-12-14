import unittest

from app import app
from schemas import AnalysisResponse, BriefSection, RequirementItem
from validator import analyze_request, process_client_reply, verify_response


class ClientReplyUpdateTests(unittest.TestCase):
    def setUp(self):
        self.analysis = analyze_request("Build a website for our company.")
        self.reply = (
            "- Delivery deadline: 25 days\n"
            "- Budget: \u20b915,000\n"
            "- Pages: Home, About Us, Products, Gallery, Contact Us\n"
            "- Feature: Contact form\n"
            "- Responsive support: Mobile, tablet, desktop\n"
            "- Acceptance criteria: All five pages must work correctly and the contact form must successfully submit enquiries."
        )

    def test_extracts_all_explicit_fields_from_one_reply(self):
        result = process_client_reply(
            self.analysis["draft_brief"], self.analysis["items"], self.reply
        )
        proposals = {proposal.target_field: proposal for proposal in result.proposals}

        self.assertEqual(
            set(proposals),
            {
                "timeline", "budget", "confirmed_scope", "features",
                "responsive_requirements", "definition_of_done",
            },
        )
        self.assertEqual(proposals["timeline"].proposed_value, "25 days")
        self.assertEqual(proposals["budget"].proposed_value, "\u20b915,000")
        self.assertEqual(
            proposals["confirmed_scope"].proposed_value.splitlines(),
            ["Home", "About Us", "Products", "Gallery", "Contact Us"],
        )
        self.assertEqual(proposals["features"].proposed_value, "Contact form")
        self.assertEqual(proposals["responsive_requirements"].proposed_value, "Mobile, tablet, desktop")
        self.assertIn("successfully submit enquiries", proposals["definition_of_done"].proposed_value)
        for proposal in result.proposals:
            self.assertTrue(proposal.quote_verified)
            self.assertIn(proposal.reply_quote, self.reply)

    def test_incomplete_values_remain_unresolved(self):
        result = process_client_reply(
            self.analysis["draft_brief"],
            self.analysis["items"],
            "Delivery deadline: soon\nBudget: affordable\nPages: many",
        )

        self.assertEqual(result.proposals, [])
        self.assertTrue(any("deadline" in item.lower() for item in result.still_unresolved))
        self.assertTrue(any("budget" in item.lower() for item in result.still_unresolved))

    def test_already_confirmed_values_do_not_create_duplicate_proposals(self):
        brief = dict(self.analysis["draft_brief"])
        brief.update({
            "timeline": "25 days",
            "budget": "\u20b915,000",
            "confirmed_scope": ["Home", "About Us", "Products", "Gallery", "Contact Us", "Contact form"],
            "responsive_requirements": "Mobile, tablet, desktop",
            "definition_of_done": "All five pages must work correctly and the contact form must successfully submit enquiries",
        })
        result = process_client_reply(brief, self.analysis["items"], self.reply)

        self.assertEqual(result.proposals, [])

    def test_request_audit_confirms_explicit_bakery_project_details(self):
        request = (
            "- Deadline: 25 days.\n"
            "- Budget: \u20b915,000.\n"
            "- Pages: Home, About Us, Products, Gallery, Contact Us.\n"
            "- Responsive: Mobile, tablet and desktop.\n"
            "- Content ownership: Client provides product images and bakery content."
        )
        response = verify_response(
            AnalysisResponse.model_validate(analyze_request(request)),
            request,
        )
        confirmed = {(item.category, item.status) for item in response.items}

        self.assertEqual(response.draft_brief.project_type, "Website")
        self.assertEqual(response.draft_brief.timeline, "25 days")
        self.assertEqual(response.draft_brief.budget, "\u20b915,000")
        self.assertEqual(
            response.draft_brief.confirmed_scope,
            ["Home", "About Us", "Products", "Gallery", "Contact Us"],
        )
        self.assertEqual(
            response.draft_brief.content_responsibility,
            "Client provides product images and bakery content",
        )
        self.assertEqual(response.draft_brief.responsive_requirements, "Mobile, Tablet, Desktop")
        for category in ("Timeline", "Budget", "Deliverable", "Content & Assets", "Design & UX"):
            self.assertIn((category, "Confirmed"), confirmed)
            self.assertFalse(any(item.category == category and item.status == "Missing" for item in response.items))

    def test_verifier_corrects_model_missing_items_when_original_has_evidence(self):
        request = "Deadline: 25 days. Budget: \u20b915,000."
        response = AnalysisResponse(
            original_text=request,
            items=[
                RequirementItem(
                    id="deadline", category="Timeline", summary="Deadline missing",
                    status="Missing", quote=None, reason="Not found",
                ),
                RequirementItem(
                    id="budget", category="Budget", summary="Budget missing",
                    status="Missing", quote=None, reason="Not found",
                ),
            ],
            draft_brief=BriefSection(project_type="Website"),
            deliverables=[],
            questions=[],
        )
        verified = verify_response(response, request)

        self.assertEqual(verified.draft_brief.timeline, "25 days")
        self.assertEqual(verified.draft_brief.budget, "\u20b915,000")
        self.assertFalse(any(
            item.status == "Missing" and item.category in ("Timeline", "Budget")
            for item in verified.items
        ))
        self.assertTrue(all(
            item.quote_verified for item in verified.items
            if item.category in ("Timeline", "Budget") and item.status == "Confirmed"
        ))

    def test_design_preference_reply_proposes_update_for_unclear_requirement(self):
        analysis = analyze_request("Build a website with a modern visual style.")
        result = process_client_reply(
            analysis["draft_brief"],
            analysis["items"],
            "I prefer a minimalist design with a warm color palette.",
            original_request=analysis["original_text"],
        )

        self.assertEqual(len(result.proposals), 1)
        proposal = result.proposals[0]
        self.assertEqual(proposal.target_field, "design_preferences")
        self.assertIn("minimalist design", proposal.proposed_value)
        self.assertTrue(proposal.quote_verified)
        self.assertTrue(proposal.related_item_id)

    def test_content_ownership_reply_proposes_update_for_missing_requirement(self):
        analysis = analyze_request("Build a website for a bakery.")
        reply = "The client will provide the product images and bakery content."
        result = process_client_reply(
            analysis["draft_brief"], analysis["items"], reply,
            original_request=analysis["original_text"],
        )

        self.assertEqual(len(result.proposals), 1)
        proposal = result.proposals[0]
        self.assertEqual(proposal.target_field, "content_responsibility")
        self.assertEqual(proposal.reply_quote, reply)
        self.assertTrue(proposal.quote_verified)
        self.assertTrue(proposal.related_item_id)

    def test_natural_replies_propose_updates_for_common_missing_requirements(self):
        analysis = analyze_request(
            "Build an e-commerce website. It should be simple and professional."
        )
        reply = (
            "Simple means a clean and minimal layout. "
            "Professional means a polished corporate style. "
            "We will use Razorpay as the payment gateway. "
            "The client will manage hosting and the domain."
        )

        result = process_client_reply(
            analysis["draft_brief"], analysis["items"], reply,
            original_request=analysis["original_text"],
        )
        proposals = {proposal.target_field: proposal for proposal in result.proposals}

        self.assertEqual(
            set(proposals),
            {"design_preferences", "payment_provider", "hosting"},
        )
        self.assertIn("clean and minimal layout", proposals["design_preferences"].proposed_value)
        self.assertIn("Razorpay", proposals["payment_provider"].proposed_value)
        self.assertIn("hosting and the domain", proposals["hosting"].proposed_value)
        self.assertTrue(all(proposal.quote_verified for proposal in result.proposals))

    def test_irrelevant_reply_returns_no_proposals_and_keeps_unresolved_items(self):
        analysis = analyze_request("Build a website for a bakery.")
        result = process_client_reply(
            analysis["draft_brief"], analysis["items"], "Thanks, I will review this.",
            original_request=analysis["original_text"],
        )

        self.assertEqual(result.proposals, [])
        self.assertTrue(result.still_unresolved)

    def test_reply_api_returns_reviewable_proposals_without_accepting_them(self):
        analysis = analyze_request("Build a website with a modern visual style.")
        with app.test_client() as client:
            response = client.post("/api/update-from-reply", json={
                "original_request": analysis["original_text"],
                "current_brief": analysis["draft_brief"],
                "current_items": analysis["items"],
                "client_reply": "I prefer a minimalist design with a warm color palette.",
            })

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(len(data["proposals"]), 1)
        self.assertEqual(data["proposals"][0]["target_field"], "design_preferences")
        self.assertTrue(data["proposals"][0]["quote_verified"])

    def test_reply_api_returns_empty_proposals_for_irrelevant_reply(self):
        analysis = analyze_request("Build a website for a bakery.")
        with app.test_client() as client:
            response = client.post("/api/update-from-reply", json={
                "original_request": analysis["original_text"],
                "current_brief": analysis["draft_brief"],
                "current_items": analysis["items"],
                "client_reply": "Thanks, I will review this.",
            })

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["proposals"], [])
        self.assertTrue(data["still_unresolved"])


if __name__ == "__main__":
    unittest.main()
