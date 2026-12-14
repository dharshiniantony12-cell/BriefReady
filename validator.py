import re
import uuid

from schemas import ClientQuestion, ConflictAlert, RequirementItem, ReplyUpdateProposal, ReplyUpdateResponse


VAGUE_TERMS = (
    "modern", "simple", "quickly", "asap", "clean", "user-friendly",
    "affordable", "professional", "attractive", "responsive", "premium"
)


def slug(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def detect_project_type(text: str) -> str:
    lower = text.lower()
    if re.search(r"\b(?:store|shop|checkout|payment|cart|e-?commerce)\b", lower):
        return "E-Commerce"
    if re.search(r"\b(?:mobile app|ios|android)\b", lower):
        return "Mobile App"
    if re.search(r"\b(?:web app|dashboard|saas|platform|login)\b", lower):
        return "Web App"
    if re.search(r"\b(?:ui|ux|design|prototype)\b", lower):
        return "UI/UX Design"
    if re.search(r"\b(?:website|landing page|pages|web)\b", lower):
        return "Website"
    return "Other"


def extract_dates(text: str):
    patterns = [
        r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:,\s*\d{4})?\b",
        r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
    ]
    found = []
    for pattern in patterns:
        found.extend(re.findall(pattern, text, re.I))
    return found


def _request_fragments(text: str):
    fragments = []
    for line in text.splitlines() or [text]:
        for raw in re.split(r"(?<=[.!?])\s+", line):
            cleaned = re.sub(r"^\s*(?:[-*•]\s+|\d+[.)]\s+)", "", raw).strip()
            if cleaned:
                fragments.append(cleaned)
    return fragments


def _request_facts(text: str):
    fragments = _request_fragments(text)
    duration_pattern = r"\d+\s+(?:(?:calendar|business|working)\s+)?(?:days?|weeks?|months?)"
    date_pattern = (
        r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
        r"\s+\d{1,2}(?:,\s*\d{4})?|\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"
    )
    budget_pattern = (
        r"(?:₹\s*\d[\d,]*(?:\.\d{1,2})?|(?:INR|Rs\.?)\s*\d[\d,]*(?:\.\d{1,2})?|"
        r"[$€£]\s*\d[\d,]*(?:\.\d{1,2})?|\d[\d,]*(?:\.\d{1,2})?\s*(?:INR|rupees?))"
    )

    facts = {
        "timeline": None,
        "budget": None,
        "scope": None,
        "content_responsibility": None,
        "responsive_requirements": None,
        "definition_of_done": None,
    }

    for fragment in fragments:
        timeline_match = re.search(
            r"\b(?:deadline|due date|delivery date|delivery time(?:frame)?|timeline|turnaround)\b"
            r"\s*(?:(?:is|will be|of|in|within|by)\s+|[:=-]\s*)?"
            r"(?:within\s+|in\s+|by\s+)?(" + duration_pattern + r"|" + date_pattern + r")",
            fragment, re.I,
        )
        if not timeline_match and re.search(r"\b(?:deliver|finish|complete|launch)\b", fragment, re.I):
            timeline_match = re.search(r"\b(?:within|in|by)\s+(" + duration_pattern + r"|" + date_pattern + r")", fragment, re.I)
        if not facts["timeline"] and timeline_match:
            facts["timeline"] = {"value": timeline_match.group(1).strip(), "quote": timeline_match.group(1).strip()}
        if not facts["timeline"]:
            date_match = re.search(date_pattern, fragment, re.I)
            if date_match:
                facts["timeline"] = {"value": date_match.group(0), "quote": date_match.group(0)}

        budget_match = re.search(budget_pattern, fragment, re.I)
        if not facts["budget"] and budget_match and re.search(r"\b(?:budget|cost|price|spend|spending|investment)\b", fragment, re.I):
            amount = budget_match.group(0).strip()
            facts["budget"] = {"value": amount, "quote": amount}

        scope_match = re.match(
            r"^(?:the\s+)?(?:pages?|screens?)\s*(?::|=|\bare\b|\binclude(?:s)?\b|\bwill include\b)\s*(.+)$",
            fragment, re.I,
        )
        if not facts["scope"] and scope_match:
            raw_value = scope_match.group(1).strip().rstrip(".;")
            if not re.fullmatch(r"\d+\s*(?:pages?|screens?)?", raw_value, re.I):
                values = re.split(r",\s*(?:(?:and|&)\s+)?|\s+(?:and|&)\s+", raw_value)
                values = list(dict.fromkeys(value.strip(" .;:-") for value in values if value.strip(" .;:-")))
                if values:
                    facts["scope"] = {"values": values, "quote": fragment}
        if not facts["scope"]:
            quantity_match = re.search(r"\b\d+\s+(?:[\w-]+\s+)?(?:pages?|screens?)\b", fragment, re.I)
            if quantity_match:
                facts["scope"] = {"values": [quantity_match.group(0)], "quote": quantity_match.group(0)}

        responsive_devices = re.findall(r"\b(?:mobile|tablet|desktop|phone|laptop|all devices)\b", fragment, re.I)
        if not facts["responsive_requirements"] and responsive_devices and re.search(r"\b(?:responsive|device|screen|mobile|tablet|desktop)\b", fragment, re.I):
            unique_devices = list(dict.fromkeys(device.casefold() for device in responsive_devices))
            facts["responsive_requirements"] = {
                "value": ", ".join(device.title() for device in unique_devices),
                "quote": fragment,
            }

        has_content_assets = re.search(r"\b(?:content|copy|text|images?|photos?|assets?)\b", fragment, re.I)
        has_content_owner = re.search(
            r"\b(?:content\s+(?:ownership|owner|provider|responsibility)|"
            r"(?:we|our team|client|the client|you|i|developer|agency)\s+"
            r"(?:(?:will|can|shall)\s+)?(?:provide|provides|supply|supplies|create|creates|write|writes|deliver|delivers))\b"
            r"|\bprovided by\b",
            fragment, re.I,
        )
        if not facts["content_responsibility"] and has_content_assets and has_content_owner:
            label_value = re.match(
                r"^content\s+(?:ownership|owner|provider|responsibility)\s*[:=-]\s*(.+)$",
                fragment, re.I,
            )
            value = label_value.group(1).strip().rstrip(".;") if label_value else fragment.rstrip(".;")
            facts["content_responsibility"] = {"value": value, "quote": fragment}

        if not facts["definition_of_done"] and re.search(
            r"\b(?:acceptance criteria|done when|complete when|approved when|success criteria)\b",
            fragment, re.I,
        ):
            facts["definition_of_done"] = {"value": fragment, "quote": fragment}

    return facts


def detect_conflicts(text: str):
    alerts = []

    def add(title, first, second, explanation):
        if first and second and first.lower() != second.lower():
            alerts.append(ConflictAlert(
                id=slug("conflict"), title=title, first_quote=first,
                second_quote=second, explanation=explanation,
            ))

    sentences = [part.strip() for part in re.split(r"(?<=[.!?\n])\s*", text) if part.strip()]
    broad_scope = next(
        (s for s in sentences if re.search(r"\b(full|complete|custom|all-in-one)\b", s, re.I)
         and re.search(r"\b(platform|e-?commerce|store|portal|accounts|animations|blog)\b", s, re.I)),
        None,
    )
    budget_sentence = next(
        (s for s in sentences if re.search(r"\b(budget|cost|price)\b", s, re.I)
         and re.search(r"\$\s*[0-9]|(?:USD|EUR|GBP)\s*[0-9]", s, re.I)),
        None,
    )
    deadline_sentence = next(
        (s for s in sentences if re.search(r"\b(tomorrow|today|asap|immediately|within\s+\d+\s+days?)\b", s, re.I)),
        None,
    )
    if broad_scope and budget_sentence and re.search(r"\$\s*(?:[0-9]{1,3})(?:\D|$)", budget_sentence):
        add("Scope and budget may clash", broad_scope, budget_sentence,
            "The request combines extensive custom scope with a very low stated budget.")
    if broad_scope and deadline_sentence:
        add("Scope and timeline may clash", broad_scope, deadline_sentence,
            "The requested custom scope may not fit the stated rapid delivery timeline.")

    single_page = next((s for s in sentences if re.search(r"\b(single|one)\s+(?:landing\s+)?page\b", s, re.I)), None)
    added_scope = next((s for s in sentences if re.search(r"\b(blog|store|member portal|multiple pages|user accounts)\b", s, re.I)), None)
    if single_page and added_scope:
        add("Scope statements conflict", single_page, added_scope,
            "A single-page scope appears inconsistent with additional site areas or functionality.")

    feature_pairs = (
        (r"\bno\s+(?:user\s+)?accounts?\b|\bwithout\s+(?:user\s+)?accounts?\b", r"\b(?:user\s+)?accounts?\b", "Account requirements conflict"),
        (r"\bno\s+(?:online\s+)?payments?\b|\bwithout\s+(?:online\s+)?payments?\b", r"\b(?:accept|take|process)\s+payments?\b|\bcheckout\b", "Payment requirements conflict"),
    )
    for negative_pattern, positive_pattern, title in feature_pairs:
        negative = next((s for s in sentences if re.search(negative_pattern, s, re.I)), None)
        positive = next((s for s in sentences if re.search(positive_pattern, s, re.I) and not re.search(negative_pattern, s, re.I)), None)
        if negative and positive:
            add(title, negative, positive, "The request both excludes and requires the same functionality.")
    return alerts


def project_gaps(project_type: str, text: str):
    lower = text.lower()
    facts = _request_facts(text)
    gaps = []
    if not facts["timeline"]:
        gaps.append(("Timeline", "A confirmed deadline or delivery date", "The schedule cannot be planned without a target date."))
    if not facts["budget"]:
        gaps.append(("Budget", "A confirmed project budget or range", "Budget affects feasible scope and delivery planning."))
    if not facts["content_responsibility"]:
        gaps.append(("Content & Assets", "Who provides copy, images, and other assets", "Ownership and handoff timing affect scope and schedule."))
    if not facts["definition_of_done"]:
        gaps.append(("Definition of Done", "Clear acceptance criteria", "Objective acceptance criteria are needed to confirm completion."))
    has_scope = facts["scope"] or re.search(r"\b\d+\s+(?:[\w-]+\s+)?(?:pages?|screens?)\b", text, re.I)
    if project_type in ("Website", "Web App", "Mobile App", "E-Commerce") and not has_scope:
        gaps.append(("Deliverable", "The number and type of pages or screens", "Page/screen scope is required to estimate effort accurately."))
    if project_type in ("Website", "Web App", "Mobile App", "E-Commerce") and not re.search(r"\b(responsive|mobile|tablet|desktop|screen sizes?)\b", lower):
        gaps.append(("Design & UX", "Responsive device and screen-size requirements", "The supported device sizes and responsive behavior should be agreed."))

    if project_type == "Website":
        if not re.search(r"\b(cms|edit(?:ing|or)? access|content management)\b", lower):
            gaps.append(("Technical & Hosting", "CMS and content editing access", "Editing access affects how the client can maintain the website."))
        if not re.search(r"\b(hosting|hosted|server|domain)\b", lower):
            gaps.append(("Technical & Hosting", "Domain and hosting ownership or account requirements", "Hosting responsibility affects deployment and ongoing ownership."))
    elif project_type == "Web App":
        if not re.search(r"\b(hosting|hosted|cloud|server|deployment)\b", lower):
            gaps.append(("Technical & Hosting", "Hosting and deployment requirements", "The hosting environment and deployment owner are not specified."))
        if re.search(r"\b(login|account|user)\b", lower) and not re.search(r"\b(roles?|permissions?|authentication|sign[\s-]?in)\b", lower):
            gaps.append(("Feature", "User roles and access permissions", "Access rules should be clear before implementing accounts."))
    elif project_type == "Mobile App":
        if not re.search(r"\b(ios|iphone|ipad|android|both platforms)\b", lower):
            gaps.append(("Technical & Hosting", "Target platform: iOS, Android, or both", "Platform choice determines development and testing scope."))
        if not re.search(r"\b(app store|play store|developer account|store account)\b", lower):
            gaps.append(("Responsibility", "App Store / Play Store accounts and publishing ownership", "Publishing requires store accounts and a clear release owner."))
    elif project_type == "E-Commerce":
        if not re.search(r"\b(stripe|paypal|square|adyen|payment gateway|payment provider)\b", lower):
            gaps.append(("Feature", "Payment provider and checkout requirements", "Payment processing must be selected and scoped."))
        if not re.search(r"\b(shipping|delivery|fulfilment|fulfillment|pickup)\b", lower):
            gaps.append(("Feature", "Shipping, delivery, or fulfilment rules", "Delivery rules affect checkout, rates, and order handling."))
        if not re.search(r"\b(hosting|hosted|cloud|domain)\b", lower):
            gaps.append(("Technical & Hosting", "Domain and hosting ownership or account requirements", "Hosting responsibility affects deployment and ongoing ownership."))

    return gaps


def _reply_segments(client_reply: str):
    label_start = (
        r"delivery\s+(?:deadline|date|timeframe)|deadline|timeline|budget|cost|"
        r"pages?(?:\s+or\s+screens?)?|screens?|features?|functionality|"
        r"acceptance\s+criteria|definition\s+of\s+done|completion\s+criteria|"
        r"success\s+criteria|content\s+(?:ownership|owner|provider|responsibility)|"
        r"assets?\s+(?:ownership|owner|provider)|responsive(?:\s+(?:support|requirements?))?|"
        r"supported\s+devices|devices|design\s+preferences?|design\s+style|visual\s+style|"
        r"style\s+preferences?"
    )
    delimiter = re.compile(
        r"\r?\n|;\s*|(?<=[.!?])\s+(?=(?:" + label_start + r")\s*[:=-])|(?<=[.!?])\s+",
        re.I,
    )
    segments = []
    for raw_segment in delimiter.split(client_reply):
        quote = raw_segment.strip()
        cleaned = re.sub(r"^\s*(?:[-*•]\s+|\d+[.)]\s+)", "", quote).strip()
        if cleaned:
            segments.append((cleaned, quote))
    return segments


def _split_scope_values(value: str):
    value = re.sub(r"^\s*(?:include|includes|including|we need|we require)\s+", "", value, flags=re.I)
    parts = re.split(r",\s*(?:(?:and|&)\s+)?|\s+(?:and|&)\s+", value)
    return list(dict.fromkeys(part.strip(" .;:-") for part in parts if part.strip(" .;:-")))


def _specific_reply_value(target_field: str, value: str):
    value = value.strip().rstrip(".;")
    if not value or re.search(r"\b(?:tbd|to be confirmed|not sure|not decided|maybe|whatever|anything|asap|soon)\b", value, re.I):
        return None
    if target_field == "timeline":
        duration = re.search(r"\b\d+\s+(?:(?:calendar|business|working)\s+)?days?\b|\b\d+\s+weeks?\b|\b\d+\s+months?\b", value, re.I)
        date = re.search(
            r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:,\s*\d{4})?\b|\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
            value, re.I,
        )
        return (duration or date).group(0) if duration or date else None
    if target_field == "budget":
        amount = re.search(
            r"(?:₹|INR\s*|Rs\.?\s*|[$€£]\s*)\s*\d[\d,]*(?:\.\d{1,2})?|\b\d[\d,]*(?:\.\d{1,2})?\s*(?:INR|rupees?)\b",
            value, re.I,
        )
        return amount.group(0).strip() if amount else None
    if target_field == "confirmed_scope":
        if re.search(r"\b\d+\s+(?:pages?|screens?)\b", value, re.I):
            return value
        if re.fullmatch(r"\s*(?:many|some|several|various|a few|multiple|tbd|to be decided|not sure)(?:\s+(?:pages?|screens?))?\s*", value, re.I):
            return None
        values = _split_scope_values(value)
        return "\n".join(values) if values else None
    if target_field == "features":
        return "\n".join(_split_scope_values(value)) if len(value.strip()) >= 3 else None
    if target_field == "responsive_requirements":
        devices = re.findall(r"\b(?:mobile|phone|tablet|desktop|laptop|all devices)\b", value, re.I)
        unique_devices = {device.casefold(): device for device in devices}
        return ", ".join(unique_devices.values()) if devices else None
    if target_field == "definition_of_done":
        if len(value) < 20 or not re.search(r"\b(?:must|should|work|complete|correct|successfully|submit|pass|load|meet|satisfy|criteria|function)\w*\b", value, re.I):
            return None
    if target_field == "content_responsibility":
        if not re.search(r"\b(?:client|we|our team|you|agency|developer|i)\b", value, re.I) and len(value) < 8:
            return None
    if target_field == "design_preferences":
        value = re.sub(r"^(?:a|an|the)\s+", "", value, flags=re.I)
        if not re.search(r"\b(?:design|style|visual|layout|color|colour|palette|aesthetic|minimalist|modern|corporate|playful|bold|classic|luxury|clean|minimal|polished)\b", value, re.I):
            return None
    if target_field == "payment_provider":
        if not re.search(r"\b(?:stripe|paypal|square|adyen|razorpay|payment\s+gateway|payment\s+provider|checkout\s+provider)\b", value, re.I):
            return None
    if target_field == "hosting":
        if not re.search(r"\b(?:hosting|hosted|domain|cloud|server|aws|azure|digitalocean|godaddy|namecheap)\b", value, re.I):
            return None
    return value


def process_client_reply(current_brief: dict, current_items: list, client_reply: str, original_request: str = ""):
    items = current_items if isinstance(current_items, list) else []
    brief = current_brief if isinstance(current_brief, dict) else {}
    segments = _reply_segments(client_reply)
    field_specs = [
        ("timeline", "Timeline", "timeline", "Timeline", r"delivery\s+(?:deadline|date|timeframe)|deadline|timeline|delivery time"),
        ("budget", "Budget", "budget", "Budget", r"budget|cost|estimated budget"),
        ("confirmed_scope", "Confirmed Scope / Pages", "confirmed_scope", "Deliverable", r"pages?(?:\s+or\s+screens?)?|screens?|scope"),
        ("features", "Features", "confirmed_scope", "Feature", r"features?|functionality"),
        ("responsive_requirements", "Responsive Requirements", "responsive_requirements", "Design & UX", r"responsive(?:\s+(?:support|requirements?))?|supported devices|devices"),
        ("content_responsibility", "Content Ownership", "content_responsibility", "Content & Assets", r"content\s+(?:ownership|owner|provider|responsibility)|assets?\s+(?:ownership|owner|provider)"),
        ("definition_of_done", "Definition of Done", "definition_of_done", "Definition of Done", r"acceptance\s+criteria|definition\s+of\s+done|completion\s+criteria|success\s+criteria"),
        ("design_preferences", "Design Preferences", "design_preferences", "Design & UX", r"design\s+preferences?|design\s+style|visual\s+style|style\s+preferences?|simple|professional"),
        ("payment_provider", "Payment Provider", "payment_provider", "Feature", r"payment(?:\s+(?:provider|gateway|service))?|checkout\s+(?:provider|service)"),
        ("hosting", "Hosting and Domain Ownership", "hosting", "Technical & Hosting", r"hosting|domain(?:\s+ownership)?|cloud\s+hosting"),
    ]
    proposals = []

    def candidate_value(target_field, segment, label_pattern):
        label_match = re.match(
            r"^\s*(?:(?:the|my|our|expected|preferred)\s+)?(?:" + label_pattern + r")\s*(?::|=|-)?\s*"
            r"(?:(?:is|are|will be|should be|includes?|include|of)\s+)?(.+?)\s*$",
            segment, re.I,
        )
        value = label_match.group(1) if label_match else None
        if value is None and target_field == "timeline":
            time_value = re.search(
                r"\b(?:within|in|by)\s+(\d+\s+(?:(?:calendar|business|working)\s+)?(?:days?|weeks?|months?)|"
                r"(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+"
                r"\d{1,2}(?:,\s*\d{4})?|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
                segment, re.I,
            )
            if time_value and re.search(r"\b(?:deadline|delivery|deliver|timeline|finish|complete|launch|due)\b", segment, re.I):
                value = time_value.group(1)
        elif value is None and target_field == "budget":
            if re.search(r"\b(?:budget|cost|price|spend|spending|investment)\b", segment, re.I):
                value = segment
        elif value is None and target_field == "responsive_requirements":
            if re.search(r"\b(?:responsive|supported devices|works? on|available on|support(?:s)?)\b", segment, re.I) and re.search(r"\b(?:mobile|phone|tablet|desktop|laptop|all devices)\b", segment, re.I):
                value = segment
        elif value is None and target_field == "content_responsibility":
            owner_statement = re.search(
                r"\b(?:we|our team|client|the client|you|i|developer|agency)\s+"
                r"(?:(?:will|can|shall)\s+)?(?:provide|provides|supply|supplies|create|creates|write|writes|deliver|delivers)\b",
                segment, re.I,
            )
            if owner_statement and re.search(r"\b(?:content|copy|text|images?|photos?|assets?)\b", segment, re.I):
                value = segment
        elif value is None and target_field == "design_preferences":
            preference = re.search(
                r"\b(?:i|we|our team|the client|client)\s+(?:would\s+)?(?:prefer|like|want)\s+(.+)",
                segment, re.I,
            )
            definition = re.search(
                r"\b(?:simple|professional)\s+(?:means|should mean|is)\s+(.+)",
                segment, re.I,
            )
            if preference:
                value = preference.group(1)
            elif definition:
                value = definition.group(1)
        elif value is None and target_field == "payment_provider":
            payment = re.search(
                r"\b(?:we|i|the client|client)\s+(?:will|would like to|want to|prefer to)?\s*"
                r"(?:use|choose|select|go with)\s+(.+)",
                segment, re.I,
            )
            if payment:
                value = payment.group(1)
        elif value is None and target_field == "hosting":
            ownership = re.search(
                r"\b(?:we|i|the client|client|the agency|the developer)\s+"
                r"(?:will|can|shall|are going to)?\s*(?:provide|manage|own|handle|take care of)\s+(.+)",
                segment, re.I,
            )
            if ownership:
                value = ownership.group(1)
        if value is None:
            return None
        return _specific_reply_value(target_field, value)

    def item_matches(item, item_category, target_field, value):
        if not isinstance(item, dict):
            return False
        if target_field == "features":
            terms = [term for term in re.findall(r"[a-z0-9]+", value.lower()) if len(term) > 3]
            return item.get("category") == "Feature" and any(term in str(item.get("summary", "")).lower() for term in terms)
        if target_field == "responsive_requirements":
            return item.get("category") == item_category and re.search(r"responsive|device|mobile|tablet|desktop", str(item.get("summary", "")), re.I)
        if target_field == "design_preferences":
            return item.get("category") == item_category and re.search(r"design|style|visual|layout|color|colour", str(item.get("summary", "")), re.I)
        return item.get("category") == item_category

    for target_field, label, brief_key, item_category, label_pattern in field_specs:
        extracted = []
        for segment, quote in segments:
            proposed_value = candidate_value(target_field, segment, label_pattern)
            if proposed_value:
                extracted.append((proposed_value, quote))
        if not extracted:
            continue

        current = brief.get(brief_key, "To be confirmed")
        list_field = target_field in ("confirmed_scope", "features")
        current_values = current if isinstance(current, list) else (
            [part.strip() for part in str(current).splitlines() if part.strip()]
            if list_field and current not in (None, "", "To be confirmed") else []
        )
        if list_field:
            incoming = []
            quotes = []
            for value, quote in extracted:
                for entry in value.splitlines():
                    if not any(existing.casefold() == entry.casefold() for existing in current_values + incoming):
                        incoming.append(entry)
                        quotes.append(quote)
            if not incoming:
                continue
            proposed_value = "\n".join(incoming)
            quote_ranges = [
                (client_reply.find(quote), client_reply.find(quote) + len(quote))
                for quote in dict.fromkeys(quotes)
                if client_reply.find(quote) >= 0
            ]
            reply_quote = client_reply[min(start for start, _ in quote_ranges):max(end for _, end in quote_ranges)]
            previous = "\n".join(current_values) if current_values else "To be confirmed"
        else:
            distinct = {}
            for value, quote in extracted:
                distinct.setdefault(value.casefold(), (value, quote))
            if len(distinct) != 1 and target_field != "design_preferences":
                continue
            if target_field == "design_preferences":
                proposed_value = "; ".join(value for value, _ in distinct.values())
                quote_ranges = [
                    (client_reply.find(quote), client_reply.find(quote) + len(quote))
                    for _, quote in distinct.values()
                    if client_reply.find(quote) >= 0
                ]
                reply_quote = client_reply[
                    min(start for start, _ in quote_ranges):max(end for _, end in quote_ranges)
                ]
            else:
                proposed_value, reply_quote = next(iter(distinct.values()))
            previous = str(current) if current not in (None, "", "To be confirmed") else "To be confirmed"
            if previous.casefold() == proposed_value.casefold():
                continue

        matching_item = next(
            (item for item in items if item.get("status") in ("Missing", "Unclear")
             and item_matches(item, item_category, target_field, proposed_value)),
            None,
        )
        if not matching_item:
            matching_item = next(
                (item for item in items if item.get("status") in ("Missing", "Unclear")
                 and item.get("category") == item_category),
                None,
            )
        if not matching_item:
            matching_item = next(
                (item for item in items if item.get("status") == "Confirmed"
                 and item_matches(item, item_category, target_field, proposed_value)),
                None,
            )
        related_id = str(matching_item.get("id", "")) if matching_item else ""
        proposal = ReplyUpdateProposal(
            field_or_item_name=label,
            previous_value=previous,
            proposed_value=proposed_value,
            reply_quote=reply_quote,
            related_item_id=related_id,
            target_field=target_field,
            requirement_category=item_category,
            quote_verified=bool(reply_quote and reply_quote in client_reply),
        )
        if proposal.quote_verified:
            proposals.append(proposal)

    # Keep support for explicitly requested extra tasks not already represented by a field proposal.
    task_segments = [
        quote for segment, quote in segments
        if re.search(r"\b(?:add|include|also need|also want|please build|please create)\b", segment, re.I)
        and re.search(r"\b(?:page|screen|feature|blog|store|portal|checkout|dashboard|report|integration|module)\b", segment, re.I)
        and quote in client_reply
    ]
    new_deliverables = list(dict.fromkeys(task_segments))
    unresolved = list(dict.fromkeys(
        str(item.get("summary", "")) for item in items
        if isinstance(item, dict) and item.get("status") in ("Missing", "Unclear")
    ))
    if original_request:
        original_facts = _request_facts(original_request)
        def is_unresolved(summary):
            normalized = summary.casefold()
            satisfied = (
                (re.search(r"deadline|delivery date|timeline", normalized) and original_facts["timeline"])
                or (re.search(r"budget|cost", normalized) and original_facts["budget"])
                or (re.search(r"content|asset|image|copy", normalized) and original_facts["content_responsibility"])
                or (re.search(r"page|screen|scope", normalized) and original_facts["scope"])
                or (re.search(r"responsive|device|screen size", normalized) and original_facts["responsive_requirements"])
                or (re.search(r"acceptance|definition of done", normalized) and original_facts["definition_of_done"])
            )
            return not satisfied

        unresolved = [summary for summary in unresolved if is_unresolved(summary)]
    return ReplyUpdateResponse(
        proposals=proposals,
        new_deliverables=new_deliverables,
        still_unresolved=unresolved,
    )


def analyze_request(text: str) -> dict:
    project_type = detect_project_type(text)
    items = []
    deliverables = []
    facts = _request_facts(text)
    exact_confirmed_patterns = [
        (r"\b(\d+\s+(?:[\w-]+\s+)?(?:pages?|screens?|items?|features?|products?))\b", "Deliverable", "Scope quantity"),
    ]
    for pattern, category, label in exact_confirmed_patterns:
        match = re.search(pattern, text, re.I)
        if match:
            quote = match.group(1 if match.lastindex else 0)
            item_id = slug("req")
            items.append({"id": item_id, "category": category, "summary": f"{label}: {quote}", "status": "Confirmed", "quote": quote, "quote_verified": False, "reason": "Explicitly stated in the request."})
            if category == "Deliverable":
                deliverables.append({"id": slug("task"), "task": quote, "completed": False})

    if facts["timeline"]:
        items.append({
            "id": slug("req"), "category": "Timeline",
            "summary": f"Deadline: {facts['timeline']['value']}",
            "status": "Confirmed", "quote": facts["timeline"]["quote"],
            "quote_verified": False, "reason": "Explicitly stated in the request."
        })
    if facts["budget"]:
        items.append({
            "id": slug("req"), "category": "Budget",
            "summary": f"Budget: {facts['budget']['value']}",
            "status": "Confirmed", "quote": facts["budget"]["quote"],
            "quote_verified": False, "reason": "Explicitly stated in the request."
        })
    if facts["scope"] and len(facts["scope"]["values"]) > 1:
        page_values = facts["scope"]["values"]
        items.append({
            "id": slug("req"), "category": "Deliverable",
            "summary": "Requested pages: " + ", ".join(page_values),
            "status": "Confirmed", "quote": facts["scope"]["quote"],
            "quote_verified": False, "reason": "The requested pages are explicitly listed."
        })
        for page in page_values:
            if not any(item["task"].casefold() == page.casefold() for item in deliverables):
                deliverables.append({"id": slug("task"), "task": page, "completed": False})
    if facts["content_responsibility"]:
        items.append({
            "id": slug("req"), "category": "Content & Assets",
            "summary": "Content ownership: " + facts["content_responsibility"]["value"],
            "status": "Confirmed", "quote": facts["content_responsibility"]["quote"],
            "quote_verified": False, "reason": "The client explicitly assigned content and asset responsibility."
        })
    if facts["responsive_requirements"]:
        items.append({
            "id": slug("req"), "category": "Design & UX",
            "summary": "Responsive support: " + facts["responsive_requirements"]["value"],
            "status": "Confirmed", "quote": facts["responsive_requirements"]["quote"],
            "quote_verified": False, "reason": "Supported devices are explicitly stated."
        })
    if facts["definition_of_done"]:
        items.append({
            "id": slug("req"), "category": "Definition of Done",
            "summary": facts["definition_of_done"]["value"],
            "status": "Confirmed", "quote": facts["definition_of_done"]["quote"],
            "quote_verified": False, "reason": "Acceptance criteria are explicitly stated."
        })

    seen_quotes = set()
    for term in VAGUE_TERMS:
        for match in re.finditer(r"\b" + re.escape(term) + r"\b", text, re.I):
            quote = match.group(0)
            if term == "responsive" and facts["responsive_requirements"]:
                continue
            key = quote.lower()
            if key in seen_quotes:
                continue
            seen_quotes.add(key)
            item_id = slug("req")
            items.append({"id": item_id, "category": "Design & UX", "summary": f'Subjective "{quote}" wording needs a concrete standard', "status": "Unclear", "quote": quote, "quote_verified": False, "reason": "The wording is subjective and can be interpreted in multiple ways."})

    for category, summary, reason in project_gaps(project_type, text):
        item_id = slug("req")
        items.append({"id": item_id, "category": category, "summary": summary, "status": "Missing", "quote": None, "quote_verified": False, "reason": reason})

    confirmed_scope = []
    if facts["scope"]:
        confirmed_scope.extend(facts["scope"]["values"])
    for item in items:
        if item["status"] == "Confirmed" and item["category"] in ("Deliverable", "Feature"):
            if (
                facts["scope"] and item["category"] == "Deliverable" and item.get("quote")
                and item["quote"].casefold() in facts["scope"]["quote"].casefold()
            ):
                continue
            scope_text = item["summary"].split(": ", 1)[-1]
            if not any(value.casefold() == scope_text.casefold() for value in confirmed_scope):
                confirmed_scope.append(scope_text)
    timeline = facts["timeline"]["value"] if facts["timeline"] else "To be confirmed"
    budget = facts["budget"]["value"] if facts["budget"] else "To be confirmed"
    content_owner = facts["content_responsibility"]["value"] if facts["content_responsibility"] else "To be confirmed"
    done_criteria = facts["definition_of_done"]["value"] if facts["definition_of_done"] else "To be confirmed"
    responsive_requirements = facts["responsive_requirements"]["value"] if facts["responsive_requirements"] else "To be confirmed"
    title_match = re.search(r"(?:project|brand|company|business)\s+(?:is\s+)?(?:called|named)\s+([A-Za-z0-9][A-Za-z0-9 &-]{1,50})", text, re.I)
    project_title = title_match.group(1).strip() if title_match else "Untitled Project"

    conflicts = detect_conflicts(text)
    questions = []
    if conflicts:
        conflict = conflicts[0]
        questions.append({
            "id": slug("q"), "priority": 1, "related_item_id": "",
            "question": f"Your request says “{conflict.first_quote}” and “{conflict.second_quote}”. Which direction should we use for planning?",
        })
    for item in items:
        if item["status"] in ("Unclear", "Missing") and len(questions) < 7:
            questions.append({
                "id": slug("q"),
                "priority": len(questions) + 1,
                "related_item_id": item["id"],
                "question": f"Could you clarify: {item['summary'].lower()}?",
            })

    if not questions:
        questions.append({"id": slug("q"), "priority": 1, "related_item_id": items[0]["id"] if items else "", "question": "Is there any additional context or an agreed definition of done that should be included?"})

    overview = "Explicitly stated scope: " + "; ".join(confirmed_scope) + "." if confirmed_scope else "The request does not provide enough confirmed scope to summarize safely."
    return {
        "original_text": text,
        "items": items,
        "draft_brief": {
            "project_title": project_title,
            "project_type": project_type,
            "overview": overview,
            "confirmed_scope": confirmed_scope,
            "timeline": timeline,
            "budget": budget,
            "content_responsibility": content_owner,
            "definition_of_done": done_criteria,
            "responsive_requirements": responsive_requirements,
            "design_preferences": "To be confirmed",
        },
        "deliverables": deliverables,
        "questions": questions,
        "conflicts": [conflict.model_dump() for conflict in conflicts],
    }


def verify_response(response, original_text: str):
    text_lower = original_text.lower()
    facts = _request_facts(original_text)
    evidence_terms = {
        "Timeline": r"deadline|due date|delivery|timeline|turnaround",
        "Budget": r"budget|cost|price|spend|amount",
        "Deliverable": r"page|screen|scope",
        "Content & Assets": r"content|asset|image|photo|copy|text",
        "Design & UX": r"responsive|device|screen size|mobile|tablet|desktop",
        "Definition of Done": r"acceptance|definition of done|completion|success criteria",
    }

    def same_requirement(category, summary):
        pattern = evidence_terms.get(category)
        return bool(pattern and re.search(pattern, summary, re.I))

    for item in response.items:
        if item.status in ("Confirmed", "Unclear") and item.quote:
            if item.quote.lower() not in text_lower:
                item.quote_verified = False
                if item.status == "Confirmed":
                    item.status = "Unclear"
                    item.reason = "UNVERIFIED AI CLAIM: The quoted text could not be found verbatim in the original request. " + item.reason
            else:
                item.quote_verified = True
        elif item.status == "Missing":
            item.quote = None
            item.quote_verified = False

    evidence_specs = [
        ("Timeline", facts["timeline"], f"Deadline: {facts['timeline']['value']}" if facts["timeline"] else "", "The deadline is explicitly stated in the original request."),
        ("Budget", facts["budget"], f"Budget: {facts['budget']['value']}" if facts["budget"] else "", "The budget is explicitly stated in the original request."),
        ("Deliverable", facts["scope"], "Requested pages: " + ", ".join(facts["scope"]["values"]) if facts["scope"] else "", "The requested scope is explicitly stated in the original request."),
        ("Content & Assets", facts["content_responsibility"], "Content ownership: " + facts["content_responsibility"]["value"] if facts["content_responsibility"] else "", "Content and asset responsibility is explicitly stated in the original request."),
        ("Design & UX", facts["responsive_requirements"], "Responsive support: " + facts["responsive_requirements"]["value"] if facts["responsive_requirements"] else "", "Supported devices are explicitly stated in the original request."),
        ("Definition of Done", facts["definition_of_done"], facts["definition_of_done"]["value"] if facts["definition_of_done"] else "", "Acceptance criteria are explicitly stated in the original request."),
    ]
    confirmed_ids = set()
    for category, fact, summary, reason in evidence_specs:
        if not fact:
            continue
        quote = fact["quote"]
        item = next(
            (candidate for candidate in response.items
             if candidate.category == category and candidate.quote
             and (candidate.quote.lower() in quote.lower() or quote.lower() in candidate.quote.lower())),
            None,
        )
        if not item:
            item = next(
                (candidate for candidate in response.items
                 if candidate.category == category and candidate.status == "Missing"
                 and same_requirement(category, candidate.summary)),
                None,
            )
        if item:
            item.status = "Confirmed"
            item.summary = summary
            item.quote = quote
            item.quote_verified = True
            item.reason = reason
            confirmed_ids.add(item.id)
        else:
            item = RequirementItem(
                id=slug("req"), category=category, summary=summary, status="Confirmed",
                quote=quote, quote_verified=True, reason=reason,
            )
            response.items.append(item)
            confirmed_ids.add(item.id)
        response.items = [
            candidate for candidate in response.items
            if candidate.id == item.id or not (
                candidate.category == category and candidate.status == "Missing"
                and same_requirement(category, candidate.summary)
            )
        ]

    if facts["timeline"]:
        response.draft_brief.timeline = facts["timeline"]["value"]
    if facts["budget"]:
        response.draft_brief.budget = facts["budget"]["value"]
    if facts["scope"]:
        combined_scope = facts["scope"]["values"] + response.draft_brief.confirmed_scope
        response.draft_brief.confirmed_scope = list(dict.fromkeys(value for value in combined_scope if value))
    if facts["content_responsibility"]:
        response.draft_brief.content_responsibility = facts["content_responsibility"]["value"]
    if facts["responsive_requirements"]:
        response.draft_brief.responsive_requirements = facts["responsive_requirements"]["value"]
    if facts["definition_of_done"]:
        response.draft_brief.definition_of_done = facts["definition_of_done"]["value"]

    response.questions = [question for question in response.questions if question.related_item_id not in confirmed_ids]
    detected_type = detect_project_type(original_text)
    if detected_type != "Other":
        response.draft_brief.project_type = detected_type
    project_type = response.draft_brief.project_type
    gaps = project_gaps(project_type, original_text)
    for category, summary, reason in gaps:
        if not any(
            item.category == category and item.status == "Missing"
            and (item.summary == summary or same_requirement(category, item.summary))
            for item in response.items
        ):
            response.items.append(RequirementItem(
                id=slug("req"), category=category, summary=summary, status="Missing",
                quote=None, quote_verified=False, reason=reason
            ))

    response.conflicts = detect_conflicts(original_text)
    if response.conflicts:
        first = response.conflicts[0]
        conflict_question = f"Your request says “{first.first_quote}” and “{first.second_quote}”. Which direction should we use for planning?"
        if not any(question.question == conflict_question for question in response.questions):
            response.questions.insert(0, ClientQuestion(
                id=slug("q"), priority=1, related_item_id="", question=conflict_question
            ))
    for index, question in enumerate(response.questions, start=1):
        question.priority = index

    valid_ids = {item.id for item in response.items}
    response.questions = [q for q in response.questions if not q.related_item_id or q.related_item_id in valid_ids]
    if not response.questions:
        for item in response.items:
            if item.status in ("Unclear", "Missing"):
                response.questions.append(ClientQuestion(
                    id=slug("q"), priority=len(response.questions) + 1,
                    related_item_id=item.id,
                    question=f"Could you clarify: {item.summary.lower()}?"
                ))
    return response
