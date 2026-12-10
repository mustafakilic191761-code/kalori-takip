"""Live Lock Screen & Home Screen Widget endpoints (read-only widget token, live summary JSON & iOS Scriptable script)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import secrets
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from app.db import get_conn
from app.schemas import WidgetSummaryResponse, WidgetTokenResponse
from app.services.auth_service import get_current_user
from app.services.nutrition_service import get_day_summary
from app.services.supplement_service import get_user_supplements_day
from app.utils import now_iso

router = APIRouter(prefix="/api/widget", tags=["widget"])
_TR_TZ = timezone(timedelta(hours=3))


def _format_token_response(token: str, rotated_at: str) -> dict[str, str]:
    return {
        "token": token,
        "summary_path": f"/api/widget/summary?wt={token}",
        "ios_script_path": f"/api/widget/ios-script?wt={token}",
        "rotated_at": rotated_at,
    }


def _get_or_create_widget_token(conn: Any, user_id: int) -> dict[str, str]:
    row = conn.execute(
        "SELECT token, rotated_at FROM user_widget_tokens WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    if row is not None:
        return _format_token_response(str(row["token"]), str(row["rotated_at"]))

    tok = secrets.token_urlsafe(24)
    now = now_iso()
    conn.execute(
        """
        INSERT INTO user_widget_tokens (user_id, token, created_at, rotated_at)
        VALUES (?, ?, ?, ?)
        """,
        (user_id, tok, now, now),
    )
    return _format_token_response(tok, now)


def _rotate_widget_token(conn: Any, user_id: int) -> dict[str, str]:
    tok = secrets.token_urlsafe(24)
    now = now_iso()
    existing = conn.execute(
        "SELECT id FROM user_widget_tokens WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    if existing is not None:
        conn.execute(
            "UPDATE user_widget_tokens SET token = ?, rotated_at = ? WHERE user_id = ?",
            (tok, now, user_id),
        )
    else:
        conn.execute(
            """
            INSERT INTO user_widget_tokens (user_id, token, created_at, rotated_at)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, tok, now, now),
        )
    return _format_token_response(tok, now)


def _resolve_widget_user(conn: Any, wt: str) -> dict[str, Any]:
    clean = (wt or "").strip()
    if len(clean) < 10:
        raise HTTPException(status_code=401, detail="Geçersiz widget anahtarı.")
    row = conn.execute(
        """
        SELECT u.id, u.username, u.display_name
        FROM user_widget_tokens uwt
        JOIN users u ON u.id = uwt.user_id
        WHERE uwt.token = ?
        LIMIT 1
        """,
        (clean,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Widget anahtarı geçersiz veya yenilenmiş.")
    return dict(row)


def _resolve_public_base_url(request: Request) -> str:
    xf_proto = (request.headers.get("X-Forwarded-Proto") or "").split(",")[0].strip()
    xf_host = (request.headers.get("X-Forwarded-Host") or request.headers.get("Host") or "").split(",")[0].strip()
    if xf_proto and xf_host:
        return f"{xf_proto}://{xf_host}".rstrip("/")
    return str(request.base_url).rstrip("/")


@router.get("/token", response_model=WidgetTokenResponse)
def get_widget_token(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    with get_conn() as conn:
        return _get_or_create_widget_token(conn, int(current_user["id"]))


@router.post("/token/rotate", response_model=WidgetTokenResponse)
def rotate_widget_token(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    with get_conn() as conn:
        return _rotate_widget_token(conn, int(current_user["id"]))


@router.get("/summary", response_model=WidgetSummaryResponse)
def get_widget_summary(
    wt: str = Query(default=""),
) -> dict[str, Any]:
    tr_now = datetime.now(_TR_TZ)
    tr_today = tr_now.date().isoformat()
    with get_conn() as conn:
        user = _resolve_widget_user(conn, wt)
        uid = int(user["id"])
        day = get_day_summary(conn, uid, tr_today)
        supp = get_user_supplements_day(conn, uid, tr_today)

    cal_target = int(round(float(day["targets"]["calories"])))
    cal_eaten = int(round(float(day["totals_eaten"]["calories"])))
    cal_left = int(round(float(day["remaining"]["calories"])))

    pro_target = int(round(float(day["targets"]["protein_g"])))
    pro_eaten = int(round(float(day["totals_eaten"]["protein_g"])))
    pro_left = int(round(float(day["remaining"]["protein_g"])))

    carbs_eaten = int(round(float(day["totals_eaten"]["carbs_g"])))
    fat_eaten = int(round(float(day["totals_eaten"]["fat_g"])))
    water_liters = round(float(day["metrics"]["water_ml"] or 0) / 1000.0, 2)

    pending_names = [
        it["name"] for it in supp["items"] if it["is_active"] and not it["taken_today"]
    ]
    supp_total = int(supp["summary"]["total_active"])
    supp_taken = int(supp["summary"]["taken_count"])

    cal_str = f"Kalan: {cal_left} kcal" if cal_left >= 0 else f"+{abs(cal_left)} kcal aşım"
    pro_str = f"{pro_left}g P" if pro_left >= 0 else "P tamam"
    if pending_names:
        short_pending = ", ".join(n.split("(")[0].strip()[:18] for n in pending_names[:3])
        lockscreen_line = f"{cal_str} • {pro_str} | Bekleyen: {short_pending}"
    elif supp_total > 0:
        lockscreen_line = f"{cal_str} • {pro_str} | Takviyeler ✓"
    else:
        lockscreen_line = f"{cal_str} • {pro_str} • Su {water_liters}L"

    return {
        "display_name": str(user["display_name"] or user["username"]),
        "date": tr_today,
        "calories_target": cal_target,
        "calories_consumed": cal_eaten,
        "calories_left": cal_left,
        "protein_target": pro_target,
        "protein_consumed": pro_eaten,
        "protein_left": pro_left,
        "carbs_consumed": carbs_eaten,
        "fat_consumed": fat_eaten,
        "water_liters": water_liters,
        "supplements_total": supp_total,
        "supplements_taken": supp_taken,
        "supplements_pending": pending_names,
        "lockscreen_line": lockscreen_line,
        "updated_at": now_iso(),
    }


@router.get("/ios-script")
def get_ios_scriptable_widget(
    request: Request,
    wt: str = Query(default=""),
) -> Response:
    with get_conn() as conn:
        user = _resolve_widget_user(conn, wt)

    base_url = _resolve_public_base_url(request)
    summary_url = f"{base_url}/api/widget/summary?wt={wt.strip()}"
    app_url = f"{base_url}/"
    safe_name = json.dumps(str(user["display_name"] or "Kalori Takip"), ensure_ascii=False)
    safe_summary_url = json.dumps(summary_url, ensure_ascii=False)
    safe_app_url = json.dumps(app_url, ensure_ascii=False)

    js_code = f"""// Kalori Takip — iOS Kilit Ekranı & Ana Ekran Canlı Widget (Scriptable)
// Kurulum: Scriptable uygulamasında yeni script açıp bu kodu yapıştırın.
// Kilit Ekranı: Özelleştir -> Widget Ekle -> Scriptable (Dikdörtgen) -> Bu scripti seçin.

const SUMMARY_URL = {safe_summary_url};
const APP_URL = {safe_app_url};
const DEFAULT_TITLE = {safe_name};

async function fetchSummary() {{
  const req = new Request(SUMMARY_URL);
  req.timeoutInterval = 12;
  return await req.loadJSON();
}}

function buildLockScreenWidget(data) {{
  const w = new ListWidget();
  w.url = APP_URL;
  const header = w.addText("🔥 " + (data.calories_left >= 0 ? data.calories_left + " kcal kaldı" : "+" + Math.abs(data.calories_left) + " kcal aşım"));
  header.font = Font.boldSystemFont(13);
  const sub = w.addText("🥩 " + (data.protein_left >= 0 ? data.protein_left + "g P kaldı" : "Protein tamam") + " • 💧 " + data.water_liters + "L");
  sub.font = Font.systemFont(11);
  sub.textOpacity = 0.85;
  const pending = (data.supplements_pending || []);
  const suppText = pending.length > 0 ? "💊 " + pending.slice(0, 2).join(", ") : "💊 Takviyeler ✓";
  const line3 = w.addText(suppText);
  line3.font = Font.systemFont(10);
  line3.textOpacity = 0.8;
  line3.lineLimit = 1;
  return w;
}}

function buildHomeWidget(data) {{
  const w = new ListWidget();
  w.url = APP_URL;
  const grad = new LinearGradient();
  grad.colors = [new Color("#0f172a"), new Color("#1e293b")];
  grad.locations = [0, 1];
  w.backgroundGradient = grad;
  w.setPadding(12, 14, 12, 14);

  const top = w.addText("Kalori Takip • " + (data.display_name || DEFAULT_TITLE));
  top.font = Font.semiboldSystemFont(11);
  top.textColor = new Color("#34d399");
  w.addSpacer(4);

  const kcal = w.addText((data.calories_left >= 0 ? data.calories_left : 0) + " kcal");
  kcal.font = Font.boldSystemFont(22);
  kcal.textColor = Color.white();

  const sub = w.addText(data.calories_consumed + " / " + data.calories_target + " kcal • P: " + data.protein_consumed + "/" + data.protein_target + "g");
  sub.font = Font.systemFont(11);
  sub.textColor = new Color("#cbd5e1");
  w.addSpacer(6);

  const pending = (data.supplements_pending || []);
  const footer = w.addText(pending.length > 0 ? "💊 Bekleyen: " + pending.slice(0, 3).join(", ") : "💊 Tüm takviyeler tamam ✓");
  footer.font = Font.mediumSystemFont(11);
  footer.textColor = pending.length > 0 ? new Color("#fbbf24") : new Color("#34d399");
  footer.lineLimit = 2;
  return w;
}}

let widget;
try {{
  const data = await fetchSummary();
  widget = config.widgetFamily === "accessoryRectangular"
    ? buildLockScreenWidget(data)
    : buildHomeWidget(data);
}} catch (err) {{
  widget = new ListWidget();
  widget.url = APP_URL;
  const t = widget.addText("Kalori Takip");
  t.font = Font.boldSystemFont(13);
  const e = widget.addText("Güncelleniyor... Dokunup aç");
  e.font = Font.systemFont(11);
}}

if (config.runsInWidget) {{
  Script.setWidget(widget);
}} else {{
  await widget.presentMedium();
}}
Script.complete();
"""
    return Response(
        content=js_code,
        media_type="text/javascript; charset=utf-8",
        headers={"Content-Disposition": 'inline; filename="KaloriTakipWidget.js"'},
    )
