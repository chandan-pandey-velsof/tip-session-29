import requests
from django.conf import settings
from django.http import HttpResponse


def index(request):
    query = request.GET.get("query", "").strip()

    # ── helpers ──────────────────────────────────────────────────────────────
    api_url   = settings.TIP_API_URL.rstrip("/")
    api_token = settings.TIP_API_TOKEN
    headers   = {"x-api-key": api_token}

    search_result = None   # raw API data dict
    error_message = None   # string shown in an error card

    if query:
        try:
            resp = requests.post(
                f"{api_url}/v1/patent-lookup/search",
                headers={**headers, "Content-Type": "application/json"},
                json={"query": query},
                timeout=15,
            )
            payload = resp.json()

            if not payload.get("status"):
                error_message = payload.get("message", "The API returned an error for that query.")
            else:
                search_result = payload.get("data", {})
        except requests.exceptions.RequestException as exc:
            error_message = f"Could not reach the TIP API: {exc}"
        except Exception as exc:
            error_message = f"Unexpected error: {exc}"

    # ── extract fields from search_result ────────────────────────────────────
    def safe(val, fallback="—"):
        return val if val not in (None, "", [], {}) else fallback

    app_data        = {}
    attorney_name   = "—"
    law_firm_name   = "—"
    assignee_name   = "—"
    examiner_name   = "—"
    filing_date     = "—"
    disposal_status = "—"
    patent_title    = "—"
    app_number      = "—"
    jurisdiction    = "—"
    quota_info      = None

    if search_result:
        jurisdiction = safe(search_result.get("jurisdiction", ""), "—").upper()
        app_number   = safe(search_result.get("application_number", ""), "—")
        quota_info   = search_result.get("quota")

        app_data = search_result.get("application", {}) or {}

        # ── Title ─────────────────────────────────────────────────────────────
        patent_title = safe(
            app_data.get("invention_title")
            or app_data.get("title")
            or app_data.get("patent_title"),
            "—",
        )

        # ── Filing date ────────────────────────────────────────────────────────
        filing_date = safe(
            app_data.get("filing_date")
            or app_data.get("effective_filing_date")
            or app_data.get("filing_date_str"),
            "—",
        )

        # ── Disposal / status ──────────────────────────────────────────────────
        disposal_status = safe(
            app_data.get("app_status")
            or app_data.get("status")
            or app_data.get("disposal_type"),
            "—",
        )

        # ── Assignee ───────────────────────────────────────────────────────────
        assignee_name = safe(
            app_data.get("assignee")
            or app_data.get("assigneeName")
            or app_data.get("assignee_name"),
            "—",
        )

        # ── Examiner ───────────────────────────────────────────────────────────
        examiner_name = safe(
            app_data.get("examiner_name")
            or app_data.get("primaryExaminer")
            or app_data.get("examiner"),
            "—",
        )

        # ── Attorney name & law firm ───────────────────────────────────────────
        # Different jurisdictions nest attorney info differently.
        atty_obj = (
            app_data.get("attorney")
            or app_data.get("correspondent")
            or {}
        )
        if isinstance(atty_obj, dict):
            attorney_name = safe(
                atty_obj.get("attorney_name")
                or atty_obj.get("name")
                or app_data.get("attorney_name")
                or app_data.get("applicant_attorney"),
                "—",
            )
            law_firm_name = safe(
                atty_obj.get("law_firm")
                or atty_obj.get("firm_name")
                or atty_obj.get("name_line_1")
                or atty_obj.get("address_line_1")
                or app_data.get("law_firm")
                or app_data.get("correspondent_name"),
                "—",
            )
        else:
            attorney_name = safe(atty_obj, "—")

        # fall-through direct fields
        if attorney_name == "—":
            attorney_name = safe(
                app_data.get("attorney_name")
                or app_data.get("applicant_attorney"),
                "—",
            )
        if law_firm_name == "—":
            law_firm_name = safe(
                app_data.get("law_firm")
                or app_data.get("correspondent_name"),
                "—",
            )

    # ── status badge helper ───────────────────────────────────────────────────
    def status_tag(status_text):
        s = status_text.lower()
        if any(k in s for k in ("patent", "grant", "allow", "issue")):
            css = "tip-tag-success"
        elif any(k in s for k in ("abandon", "reject", "lapse")):
            css = "tip-tag-error"
        elif any(k in s for k in ("pend", "review", "process", "exam")):
            css = "tip-tag-warning"
        else:
            css = "tip-tag-default"
        return f'<span class="tip-tag {css}">{status_text}</span>'

    # ── Build quota snippet ───────────────────────────────────────────────────
    quota_html = ""
    if quota_info:
        used      = quota_info.get("used", "?")
        limit     = quota_info.get("limit", "?")
        remaining = quota_info.get("remaining", "?")
        quota_html = f"""
        <div style="margin-top:1rem; color:var(--tip-text-secondary); font-size:.82rem;">
            API quota — used: <strong>{used}</strong> &nbsp;|&nbsp;
            remaining: <strong>{remaining}</strong> &nbsp;/&nbsp; {limit}
        </div>"""

    # ── Result section ────────────────────────────────────────────────────────
    result_html = ""

    if error_message:
        result_html = f"""
        <div class="tip-card" style="border-left:4px solid var(--tip-error, #e53e3e); margin-top:2rem;">
            <h3 style="color:var(--tip-error, #e53e3e); margin:0 0 .5rem;">Error</h3>
            <p style="margin:0; color:var(--tip-text-secondary);">{error_message}</p>
        </div>"""

    elif search_result:
        # ── stat row ──────────────────────────────────────────────────────────
        stats_html = f"""
        <div class="tip-stats-row" style="margin-bottom:1.5rem;">
            <div class="tip-card" style="flex:1; min-width:150px;">
                <div style="font-size:.78rem; color:var(--tip-text-secondary); text-transform:uppercase;
                            letter-spacing:.06em; margin-bottom:.3rem;">Jurisdiction</div>
                <div class="tip-card-value" style="font-size:1.4rem;">{jurisdiction}</div>
            </div>
            <div class="tip-card" style="flex:1; min-width:150px;">
                <div style="font-size:.78rem; color:var(--tip-text-secondary); text-transform:uppercase;
                            letter-spacing:.06em; margin-bottom:.3rem;">Application No.</div>
                <div class="tip-card-value" style="font-size:1.4rem;">{app_number}</div>
            </div>
            <div class="tip-card" style="flex:1; min-width:150px;">
                <div style="font-size:.78rem; color:var(--tip-text-secondary); text-transform:uppercase;
                            letter-spacing:.06em; margin-bottom:.3rem;">Filing Date</div>
                <div class="tip-card-value" style="font-size:1.4rem;">{filing_date}</div>
            </div>
            <div class="tip-card" style="flex:1; min-width:150px;">
                <div style="font-size:.78rem; color:var(--tip-text-secondary); text-transform:uppercase;
                            letter-spacing:.06em; margin-bottom:.3rem;">Disposal Status</div>
                <div class="tip-card-value" style="font-size:1.1rem;">{status_tag(disposal_status)}</div>
            </div>
        </div>"""

        # ── detail table ─────────────────────────────────────────────────────
        rows = [
            ("Attorney Name",   attorney_name),
            ("Law Firm Name",   law_firm_name),
            ("Assignee Name",   assignee_name),
            ("Examiner Name",   examiner_name),
            ("Filing Date",     filing_date),
            ("Disposal Status", disposal_status),
        ]

        table_rows_html = ""
        for label, value in rows:
            if label == "Disposal Status":
                display = status_tag(value)
            else:
                display = value
            table_rows_html += f"""
            <tr>
                <td style="font-weight:600; color:var(--tip-text-secondary);
                           width:220px; white-space:nowrap;">{label}</td>
                <td>{display}</td>
            </tr>"""

        result_html = f"""
        <div style="margin-top:2rem;">
            <!-- Title card -->
            <div class="tip-card" style="margin-bottom:1.5rem;">
                <div style="font-size:.78rem; text-transform:uppercase; letter-spacing:.06em;
                            color:var(--tip-text-secondary); margin-bottom:.4rem;">Patent Title</div>
                <div style="font-size:1.15rem; font-weight:700; color:var(--tip-primary);">
                    {patent_title}
                </div>
            </div>

            <!-- Stat tiles -->
            {stats_html}

            <!-- Detail table -->
            <div class="tip-card" style="padding:0; overflow:hidden;">
                <div style="padding:1rem 1.25rem; border-bottom:1px solid var(--tip-border, #e2e8f0);">
                    <h3 style="margin:0; font-size:1rem;">Patent Details</h3>
                </div>
                <div class="tip-table-wrap">
                    <table class="tip-table">
                        <tbody>
                            {table_rows_html}
                        </tbody>
                    </table>
                </div>
            </div>
            {quota_html}
        </div>"""

    # ── no-query placeholder ──────────────────────────────────────────────────
    elif not query:
        result_html = """
        <div class="tip-card" style="margin-top:2rem; text-align:center;
                                     padding:2.5rem 1rem; color:var(--tip-text-secondary);">
            <svg width="48" height="48" fill="none" viewBox="0 0 24 24"
                 style="margin-bottom:1rem; opacity:.4;"
                 stroke="currentColor" stroke-width="1.5">
                <circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/>
            </svg>
            <p style="font-size:1rem; margin:0;">
                Enter a patent application number, publication number, or patent number above
                and press <strong>Search</strong>.
            </p>
        </div>"""

    # ── full page ─────────────────────────────────────────────────────────────
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Patent Lookup — TriangleIP</title>
    <link rel='stylesheet' href='/static/tip_design.css'>
    <style>
        /* ── search bar ── */
        .tip-search-wrap {{
            display: flex;
            gap: .75rem;
            align-items: stretch;
            margin-top: 1.5rem;
        }}
        .tip-search-input {{
            flex: 1;
            padding: .65rem 1rem;
            font-size: 1rem;
            font-family: inherit;
            border: 1.5px solid var(--tip-border, #cbd5e0);
            border-radius: 8px;
            outline: none;
            background: var(--tip-surface, #fff);
            color: var(--tip-text, #1a202c);
            transition: border-color .15s;
        }}
        .tip-search-input:focus {{
            border-color: var(--tip-primary);
            box-shadow: 0 0 0 3px color-mix(in srgb, var(--tip-primary) 15%, transparent);
        }}
        .tip-hint {{
            font-size: .8rem;
            color: var(--tip-text-secondary);
            margin-top: .45rem;
        }}
    </style>
</head>
<body>
    <nav class="tip-navbar">
        <a class="tip-navbar-brand" href="/">TriangleIP</a>
    </nav>

    <div class="tip-page">
        <h1 class="tip-page-title">Patent Lookup</h1>
        <p style="color:var(--tip-text-secondary); margin-top:-.25rem; margin-bottom:1.5rem;">
            Search any US or international patent by application number, publication number,
            or patent number.
        </p>

        <!-- Search form -->
        <div class="tip-card">
            <form method="GET" action="/">
                <div class="tip-search-wrap">
                    <input
                        class="tip-search-input"
                        type="text"
                        name="query"
                        value="{query}"
                        placeholder="e.g. 16/687,273 &nbsp;·&nbsp; US8623891 &nbsp;·&nbsp; EP1514569A1"
                        autocomplete="off"
                        spellcheck="false"
                    />
                    <button class="tip-btn tip-btn-primary" type="submit">
                        Search
                    </button>
                    {"" if not query else '<a href="/" class="tip-btn tip-btn-outline">Clear</a>'}
                </div>
                <p class="tip-hint">
                    Supports US application numbers, US publication / patent numbers, and
                    international (EP, WO, …) numbers.
                </p>
            </form>
        </div>

        <!-- Result / placeholder -->
        {result_html}
    </div>
</body>
</html>"""

    return HttpResponse(html, content_type="text/html")
