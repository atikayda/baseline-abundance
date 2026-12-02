#!/usr/bin/env python3
"""
Automated fetcher for National Health Workforce Dataset (NHWDS) General Practitioners
by ASGS 2021 Statistical Area Level 3 (SA3) from the Department of Health, Disability
and Ageing Health Workforce Data Tool (https://hwd.health.gov.au/webapi/).

Fetches latest available year (dynamically selected from the Year dimension — e.g. 2025):
  - Rows:    All ASGS 2021 SA3 regions (level 2)
  - Columns: Number of Practitioners (Headcount), FTE Total, FTE Clinical, Hours Total, Hours Clinical
  - Filters: Year = latest, Primary Speciality = General practice, Workforce Status = Employed

Credentials:
  Reads standard environment variables HWDHEALTH_USER and HWDHEALTH_PASS.
  Always logs out cleanly in a finally block (SuperWEB2 enforces single-session login).

Output:
  data/cache/medicare_health/hwd_gp_sa3.csv
"""

from __future__ import annotations

import http.cookiejar
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "cache" / "medicare_health" / "hwd_gp_sa3.csv"

BASE = "https://hwd.health.gov.au/webapi"
LOGIN_URL = f"{BASE}/jsf/login.xhtml"
CAT_URL = f"{BASE}/jsf/dataCatalogueExplorer.xhtml"
DB_TREE_URL = f"{BASE}/rest/catalogue/databases/tree"
TV_URL = f"{BASE}/jsf/tableView/tableView.xhtml"
TREE_URL = f"{BASE}/rest/catalogue/tableSchema/tree"
LEVEL_URL = f"{BASE}/rest/catalogue/tableSchema/tree/level"
DL_URL = f"{BASE}/downloadTable?type=csv_string"

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7; rv:161.0) Gecko/20100101 Firefox/161.0"

# NHWDS schema keys (ALLPROF2022)
SUM_ROOT = "ISFzdW1Sb290ISE"
YEAR_FLD = "U1hWNF9fT0RUX0ZBQ1RfTURDTF8yNV9fT0RUX0ZBQ1RfX0VYVFJBQ1RfWUVBUl9GTEQ"
EMP_GRP = "U1hWNF9fT0RUX0ZBQ1RfTURDTF8yNV9fRW1wbG95bWVudF9YR1JQ"
WF_STATUS_FLD = "U1hWNF9fT0RUX0ZBQ1RfTURDTF8yNV9fT0RUX0ZBQ1RfX1dGX1NUQVRVU19GTEQ"
PRIM_SPEC_FLD = "U1hWNF9fT0RUX0ZBQ1RfTURDTF8yNV9fT0RUX0ZBQ1RfX1BSSU1BUllfU1BFQ19GTEQ"
GEO_GRP = "U1hWNF9fT0RUX0ZBQ1RfTURDTF8yNV9fR2VvZ3JhcGh5X1hHUlA"
ASGS_SA3_FLD = "U1hWNF9fT0RUX0ZBQ1RfTURDTF8yNV9fT0RUX0ZBQ1RfX0dFT19TQTNfRkxE"

ADD_RENDER = (
    "catalogueItemPageHeadings messagePanel pageForm:dataControlPanel docModalPanel "
    "downloadControl largeTableModePanel pageForm:footNotePanel progressPanel headerForm "
    "linkForm:linkPanel treeForm:refreshTableViewSchemaTree buttonForm:buttonPanel "
    "linkForm:selNodeCount pageForm:dataPanel searchResultMessage schemaSearchResultPagination"
)


def nested_map(path: list[str], leaf_obj: dict) -> dict:
    cur = leaf_obj
    for k in reversed(path):
        cur = {k: cur} if k == path[-1] else {k: {"children": cur}}
    return cur


def nested_expand(path: list[str]) -> dict:
    cur = {"value": True}
    for k in reversed(path):
        cur = {k: cur} if k == path[-1] else {k: {"value": True, "children": cur}}
    return cur


def merge_dicts(a: dict, b: dict) -> dict:
    out = dict(a)
    for k, v in b.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = merge_dicts(out[k], v)
        else:
            out[k] = v
    return out


class HWDSession:
    def __init__(self) -> None:
        self.cj = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cj))
        self.last_url = LOGIN_URL
        self.last_html = ""
        self.vs = ""

    def _update_vs(self, text: str) -> None:
        # Prefer the authoritative MyFaces partial-response ViewState update over form inputs in CDATA
        m2 = re.search(r'<update[^>]*ViewState[^>]*><!\[CDATA\[([^\]]+)\]\]>', text)
        if m2:
            self.vs = m2.group(1)
            return
        m = re.search(r'name="jakarta\.faces\.ViewState"[^>]*value="([^"]+)"', text)
        if m:
            self.vs = m.group(1)

    def get_bytes(self, url: str, headers: dict | None = None) -> tuple[int, str, bytes]:
        hdrs = {"User-Agent": UA, "Accept": "*/*"}
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(url, headers=hdrs)
        with self.opener.open(req, timeout=60) as resp:
            raw = resp.read()
            return resp.status, resp.geturl(), raw

    def get_text(self, url: str, headers: dict | None = None) -> tuple[int, str, str]:
        st, final_url, raw = self.get_bytes(url, headers=headers)
        txt = raw.decode("utf-8", errors="replace")
        if "/jsf/" in final_url:
            self.last_url = final_url
        if "<html" in txt[:500].lower() or "optionsForm" in txt:
            self.last_html = txt
        self._update_vs(txt)
        return st, final_url, txt

    def get_json(self, url: str, lock_url: str = "/webapi/jsf/tableView/tableView.xhtml") -> dict:
        _, _, raw = self.get_bytes(
            url,
            headers={
                "Accept": "application/json",
                "Referer": self.last_url,
                "lock-url": lock_url,
            },
        )
        return json.loads(raw.decode("utf-8", errors="replace"))

    def post_form(self, url: str, data: dict, ajax: bool = True, referer: str | None = None) -> str:
        hdrs = {
            "User-Agent": UA,
            "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
            "Origin": "https://hwd.health.gov.au",
            "Referer": referer or self.last_url,
        }
        if ajax:
            hdrs["Faces-Request"] = "partial/ajax"
        req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode("utf-8"), headers=hdrs)
        with self.opener.open(req, timeout=60) as resp:
            txt = resp.read().decode("utf-8", errors="replace")
        self._update_vs(txt)
        return txt

    def post_json(self, url: str, obj: dict, lock_url: str = "/webapi/jsf/tableView/tableView.xhtml") -> dict:
        hdrs = {
            "User-Agent": UA,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Origin": "https://hwd.health.gov.au",
            "Referer": self.last_url,
            "lock-url": lock_url,
        }
        req = urllib.request.Request(url, data=json.dumps(obj).encode("utf-8"), headers=hdrs)
        with self.opener.open(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))

    def login(self, user: str, password: str) -> None:
        self.get_text(LOGIN_URL)
        resp = self.post_form(
            LOGIN_URL,
            {
                "j_id_3p_SUBMIT": "1",
                "j_id_3p": "j_id_3p",
                "jakarta.faces.ViewState": self.vs,
                "r": "",
                "username": user,
                "password": password,
                "jakarta.faces.behavior.event": "action",
                "jakarta.faces.source": "j_id_3q",
                "jakarta.faces.partial.ajax": "true",
                "jakarta.faces.partial.execute": "j_id_3q",
            },
            ajax=True,
            referer=LOGIN_URL,
        )
        if "dataCatalogueExplorer" not in resp and "redirect" not in resp:
            raise RuntimeError("HWD login failed (no redirect to catalogue)")

    def logout(self) -> None:
        try:
            m = re.search(r"submitForm\('optionsForm','(optionsForm:[^']+)'\)", self.last_html)
            if self.vs and m:
                self.post_form(
                    self.last_url,
                    {
                        "optionsForm_SUBMIT": "1",
                        "optionsForm:_idcl": m.group(1),
                        "jakarta.faces.ViewState": self.vs,
                    },
                    ajax=False,
                )
            self.get_bytes(f"{LOGIN_URL}?loggedOut=true")
        except Exception:
            pass

    def click_button(self, form_id: str, button_id: str, render: str, execute: str | None = None) -> str:
        payload = {
            form_id: form_id,
            f"{form_id}_SUBMIT": "1",
            "jakarta.faces.ViewState": self.vs,
            "jakarta.faces.behavior.event": "action",
            "jakarta.faces.partial.event": "click",
            "jakarta.faces.source": button_id,
            "jakarta.faces.partial.ajax": "true",
            "jakarta.faces.partial.execute": execute or button_id,
        }
        if render:
            payload["jakarta.faces.partial.render"] = render
        return self.post_form(TV_URL, payload, ajax=True)

    def clear_tree_selection(self) -> None:
        self.post_json(TREE_URL, {"nodeState": {"all": {}}})

    def select_paths(self, paths: list[list[str]], leaf_obj: dict | None = None) -> None:
        self.clear_tree_selection()
        sel: dict = {}
        leaf = leaf_obj or {"value": True}
        for p in paths:
            sel = merge_dicts(sel, nested_map(p, leaf))
        self.post_json(TREE_URL, {"nodeState": {"set": sel}})


def _extract_js_fn(html: str, fn_name: str) -> tuple[str, str, str]:
    m = re.search(
        rf"var {re.escape(fn_name)} = .*?myfaces\.ab\('([^']+)',event,'action','([^']*)','([^']*)'",
        html,
        re.S,
    )
    if not m:
        raise RuntimeError(f"Could not find JSF handler for {fn_name}")
    return m.group(1), m.group(2), m.group(3)


def fetch_gp_sa3_csv() -> Path:
    user = os.environ.get("HWDHEALTH_USER", "").strip()
    password = os.environ.get("HWDHEALTH_PASS", "").strip()
    if not user or not password:
        raise RuntimeError("Set HWDHEALTH_USER and HWDHEALTH_PASS environment variables to fetch HWD GP SA3 data.")

    sess = HWDSession()
    try:
        sess.login(user, password)

        # Open a clean blank New Table on NHWDS (ALLPROF2022) via dataCatalogueExplorer
        _, _, cat_html = sess.get_text(CAT_URL)
        od_src, od_exec, od_rend = _extract_js_fn(cat_html, "openDatabase")
        idx_od = cat_html.find(od_src)
        forms_before = re.findall(r'<form[^>]*id="([^"]+)"', cat_html[:idx_od])
        od_form = forms_before[-1] if forms_before else "j_id_44"

        cat_lock = "/webapi/jsf/dataCatalogueExplorer.xhtml"
        sess.get_json(DB_TREE_URL, lock_url=cat_lock)
        sess.post_json(
            DB_TREE_URL,
            {"currentNode": ["cm9vdA", "RE9ISFdE", "QUxMUFJPRjIwMjI"]},
            lock_url=cat_lock,
        )
        od_xml = sess.post_form(
            CAT_URL,
            {
                od_form: od_form,
                f"{od_form}_SUBMIT": "1",
                "jakarta.faces.ViewState": sess.vs,
                "jakarta.faces.behavior.event": "action",
                "jakarta.faces.source": od_src,
                "jakarta.faces.partial.ajax": "true",
                "jakarta.faces.partial.execute": od_exec or od_src,
                "jakarta.faces.partial.render": od_rend or "messagePanel",
            },
            ajax=True,
        )
        m_redir = re.search(r'<redirect url="([^"]+)"', od_xml)
        tv_target = f"https://hwd.health.gov.au{m_redir.group(1)}" if m_redir else TV_URL
        _, _, tv_html = sess.get_text(tv_target)

        upd_src, upd_exec, upd_rend = _extract_js_fn(tv_html, "updateTabulationProgress")
        post_src, post_exec, post_rend = _extract_js_fn(tv_html, "postTabulationRenderAndClose")

        # Schema pane is open by default on a New Table; open it only if not already rendered
        if "tableSchemaTreeOnSelect" in tv_html:
            pane_xml = tv_html
        else:
            pane_xml = sess.post_form(
                TV_URL,
                {
                    "hideSchemaForm": "hideSchemaForm",
                    "hideSchemaForm_SUBMIT": "1",
                    "jakarta.faces.ViewState": sess.vs,
                    "jakarta.faces.behavior.event": "action",
                    "jakarta.faces.partial.event": "click",
                    "jakarta.faces.source": "hideSchemaPane",
                    "jakarta.faces.partial.ajax": "true",
                    "jakarta.faces.partial.execute": "hideSchemaForm",
                    "jakarta.faces.partial.render": "schemaPane pageForm:customiseTableMessage",
                },
                ajax=True,
            )
        os_src, os_exec, os_rend = _extract_js_fn(pane_xml, "tableSchemaTreeOnSelect")
        os_form = os_src.split(":")[0]

        def notify_selection() -> str:
            return sess.post_form(
                TV_URL,
                {
                    os_form: os_form,
                    f"{os_form}_SUBMIT": "1",
                    "jakarta.faces.ViewState": sess.vs,
                    "jakarta.faces.behavior.event": "action",
                    "jakarta.faces.source": os_src,
                    "jakarta.faces.partial.ajax": "true",
                    "jakarta.faces.partial.execute": os_exec or os_src,
                    "jakarta.faces.partial.render": os_rend,
                },
                ajax=True,
            )

        def check_resp(label: str, xml: str) -> None:
            if "<redirect" in xml and "logout" in xml:
                idx = xml.find("<redirect")
                raise RuntimeError(f"{label} redirected to logout: {xml[max(0, idx-40):idx+180]}")

        # Initialize schema tree & expand Year, Primary Speciality, and Workforce Status
        sess.get_json(TREE_URL)
        for p in ([YEAR_FLD], [EMP_GRP, PRIM_SPEC_FLD], [EMP_GRP, WF_STATUS_FLD]):
            sess.post_json(
                TREE_URL,
                {
                    "expandedNodes": {"set": nested_expand(p)},
                    "returnNode": {"node": p, "data": True, "state": True, "expanded": True},
                },
            )

        full_tree = sess.get_json(TREE_URL)

        def find_node(nodes: list[dict], target_key: str) -> dict | None:
            for n in nodes:
                if n.get("key") == target_key:
                    return n
                found = find_node(n.get("children") or [], target_key)
                if found:
                    return found
            return None

        # Dynamically choose latest available year (e.g. 2025)
        year_node = find_node(full_tree.get("nodeList", []), YEAR_FLD)
        year_children = year_node.get("children") or [] if year_node else []
        year_children_sorted = sorted(year_children, key=lambda c: int(c["data"]["name"]) if c["data"]["name"].isdigit() else 0)
        latest_year_key = year_children_sorted[-1]["key"]
        latest_year_name = year_children_sorted[-1]["data"]["name"]

        # Find "General practice" under Primary Speciality
        spec_node = find_node(full_tree.get("nodeList", []), PRIM_SPEC_FLD)
        gp_key = None
        for c in (spec_node.get("children") or [] if spec_node else []):
            if c["data"]["name"].strip().lower() == "general practice":
                gp_key = c["key"]
                break
        if not gp_key:
            raise RuntimeError("Could not find 'General practice' under Primary Speciality")

        # Expand "In labour force in Australia" to find "Employed in Australia working in registered profession"
        wf_node = find_node(full_tree.get("nodeList", []), WF_STATUS_FLD)
        in_lf_key = None
        for c in (wf_node.get("children") or [] if wf_node else []):
            if "in labour force" in c["data"]["name"].strip().lower():
                in_lf_key = c["key"]
                break
        wf_filter_path = [EMP_GRP, WF_STATUS_FLD, in_lf_key] if in_lf_key else None
        if in_lf_key:
            sess.post_json(
                TREE_URL,
                {
                    "expandedNodes": {"set": nested_expand([EMP_GRP, WF_STATUS_FLD, in_lf_key])},
                    "returnNode": {"node": [EMP_GRP, WF_STATUS_FLD, in_lf_key], "data": True, "state": True, "expanded": True},
                },
            )
            full_tree2 = sess.get_json(TREE_URL)
            in_lf_node = find_node(full_tree2.get("nodeList", []), in_lf_key)
            for c in (in_lf_node.get("children") or [] if in_lf_node else []):
                if "employed" in c["data"]["name"].strip().lower() and "registered profession" in c["data"]["name"].strip().lower():
                    wf_filter_path = [EMP_GRP, WF_STATUS_FLD, in_lf_key, c["key"]]
                    print(f"[HWD] Workforce filter: {c['data']['name']} ({c['key']})")
                    break

        print(f"[HWD] Building SA3 table for Year={latest_year_name} ({latest_year_key}), Primary Speciality=General practice ({gp_key})")

        # Step A: Select ALL ASGS 2021 SA3s (level 2) -> onSelect -> Add to Row
        sess.clear_tree_selection()
        lv = sess.post_json(LEVEL_URL, {"node": [GEO_GRP, ASGS_SA3_FLD], "level": 2})
        if lv.get("limitExceeded"):
            raise RuntimeError("SA3 selection limit exceeded")
        os_r = notify_selection()
        check_resp("onSelect(SA3)", os_r)
        r_add = sess.click_button("buttonForm", "buttonForm:addR", ADD_RENDER)
        check_resp("addR", r_add)
        print(f"[HWD] addR ok (len={len(r_add)})")

        # Step B: Select Summation Sums (Number of Practitioners, FTE Total, FTE Clinical, Hours Total, Hours Clinical) -> Add to Column
        sess.clear_tree_selection()
        sess.post_json(LEVEL_URL, {"node": [SUM_ROOT], "level": 1})
        notify_selection()
        c_add = sess.click_button("buttonForm", "buttonForm:addC", ADD_RENDER)
        check_resp("addC", c_add)
        print(f"[HWD] addC ok (len={len(c_add)})")

        # Step C: Add Filters (Year=latest, Primary Speciality=General practice, Workforce Status=Employed)
        filter_paths = [
            [YEAR_FLD, latest_year_key],
            [EMP_GRP, PRIM_SPEC_FLD, gp_key],
        ]
        if wf_filter_path:
            filter_paths.append(wf_filter_path)
        for fp in filter_paths:
            sess.select_paths([fp], leaf_obj={"value": True})
            notify_selection()
            s_add = sess.click_button("buttonForm", "buttonForm:addS", ADD_RENDER)
            check_resp(f"addS({fp[-1]})", s_add)
            print(f"[HWD] addS {fp[-1]} ok (len={len(s_add)})")

        # Step D: Retrieve Data & poll tabulation progress until complete
        ret_xml = sess.click_button(
            "pageForm",
            "pageForm:retrieveDataButton",
            "messagePanel pageForm:tableRetrievalStateElements",
        )
        print(f"[HWD] retrieveData triggered (len={len(ret_xml)})")

        upd_form = upd_src.split(":")[0]
        post_form_id = post_src.split(":")[0]
        for attempt in range(30):
            time.sleep(1.0)
            poll_xml = sess.post_form(
                TV_URL,
                {
                    upd_form: upd_form,
                    f"{upd_form}_SUBMIT": "1",
                    "jakarta.faces.ViewState": sess.vs,
                    "jakarta.faces.behavior.event": "action",
                    "jakarta.faces.source": upd_src,
                    "jakarta.faces.partial.ajax": "true",
                    "jakarta.faces.partial.execute": upd_exec or upd_src,
                    "jakarta.faces.partial.render": upd_rend,
                },
                ajax=True,
            )
            m_prog = re.search(r'id="tableRetrievalProgress">(\d+)<', poll_xml)
            m_done = re.search(r'id="tableRenderComplete">(true|false)<', poll_xml)
            prog = int(m_prog.group(1)) if m_prog else -1
            done = (m_done.group(1) == "true") if m_done else False
            if attempt % 3 == 0 or done or prog >= 100:
                print(f"[HWD] Tabulation progress={prog} renderComplete={done}")
            if done or prog >= 100:
                break

        # Finalize table render
        sess.post_form(
            TV_URL,
            {
                post_form_id: post_form_id,
                f"{post_form_id}_SUBMIT": "1",
                "jakarta.faces.ViewState": sess.vs,
                "jakarta.faces.behavior.event": "action",
                "jakarta.faces.source": post_src,
                "jakarta.faces.partial.ajax": "true",
                "jakarta.faces.partial.execute": post_exec or post_src,
                "jakarta.faces.partial.render": post_rend,
            },
            ajax=True,
        )

        # Step E: Trigger CSV_STRING download & fetch CSV
        dl_xml = sess.post_form(
            TV_URL,
            {
                "downloadControl:downloadType": "CSV_STRING",
                "downloadControl_SUBMIT": "1",
                "jakarta.faces.ViewState": sess.vs,
                "jakarta.faces.behavior.event": "action",
                "jakarta.faces.partial.event": "click",
                "jakarta.faces.source": "downloadControl:downloadGoButton",
                "jakarta.faces.partial.ajax": "true",
                "downloadControl": "downloadControl",
                "jakarta.faces.partial.execute": "downloadControl downloadControl:downloadGoButton",
            },
            ajax=True,
        )
        print(f"[HWD] downloadGoButton len={len(dl_xml)} has_redirect={'downloadTable' in dl_xml}")
        if "downloadTable" not in dl_xml:
            print("  dl_xml:", dl_xml[:350].replace("\n", " "))

        st_dl, _, csv_bytes = sess.get_bytes(DL_URL)
        csv_text = csv_bytes.decode("utf-8", errors="replace")
        if st_dl != 200 or len(csv_bytes) < 500 or "Download file failed" in csv_text:
            raise RuntimeError(f"Download failed (status={st_dl}, len={len(csv_bytes)}): {csv_text[:200]}")

        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUT_PATH.write_bytes(csv_bytes)
        lines = csv_text.splitlines()
        print(f"[HWD] Saved {OUT_PATH} ({len(csv_bytes):,} bytes, {len(lines)} lines)")
        for ln in lines[:22]:
            print("  ", ln)
        return OUT_PATH
    finally:
        sess.logout()
        print("[HWD] Logged out cleanly.")


if __name__ == "__main__":
    fetch_gp_sa3_csv()
