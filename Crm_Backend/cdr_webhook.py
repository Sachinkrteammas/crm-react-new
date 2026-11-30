# Crm_Backend/cdr_webhook.py

from fastapi import APIRouter, HTTPException, Depends, Body, Query
from sqlalchemy.orm import Session
from sqlalchemy import text, bindparam
from database import get_db4
from datetime import datetime, time, date
from pydantic import BaseModel
from typing import Optional, Any
import logging
import os
import json


router = APIRouter(
    prefix="/api/webhook",
    tags=["CDR Webhook"]
)


# =========================
# LOG FILE SETUP
# =========================


LOG_FOLDER = "logs"

if not os.path.exists(LOG_FOLDER):
    os.makedirs(LOG_FOLDER)

logger = logging.getLogger("cdr_webhook_logger")

logger.setLevel(logging.INFO)

file_handler = logging.FileHandler(
    f"{LOG_FOLDER}/cdr_webhook.log"
)

formatter = logging.Formatter(
    "%(asctime)s | %(levelname)s | %(message)s"
)

file_handler.setFormatter(formatter)

if not logger.handlers:
    logger.addHandler(file_handler)


# =========================
# REQUEST MODEL
# =========================

class CDRWebhookRequest(BaseModel):
    client_id: Optional[str] = None
    date_time: Optional[str] = None
    call_uuid: Optional[str] = None
    customer_name: Optional[str] = None
    customer_number: Optional[str] = None
    contact_unique_id: Optional[str] = None
    did_clid: Optional[str] = None
    created_on: Optional[str] = None
    campaign_name: Optional[str] = None
    queue_name: Optional[str] = None
    list_name: Optional[str] = None
    call_direction: Optional[str] = None
    call_status: Optional[str] = None
    agent_name: Optional[str] = None
    agent_username: Optional[str] = None
    agent_number: Optional[str] = None
    abandoned_on_agents: Optional[str] = None
    customer_call_setup_time: Optional[int] = None
    duration: Optional[str] = None
    total_call_duration: Optional[str] = None
    wrapup_time: Optional[str] = None
    total_hold_time: Optional[str] = None
    hold_time_detail: Optional[str] = None
    total_mute_time: Optional[str] = None
    mute_time_detail: Optional[str] = None
    agent_ringing_time: Optional[str] = None
    hangup_cause: Optional[str] = None
    hangup_cause_code: Optional[str] = None
    call_type: Optional[str] = None
    disposition: Optional[str] = None
    sub_disposition_1: Optional[str] = None
    sub_disposition_2: Optional[str] = None
    sub_disposition_3: Optional[str] = None
    sub_disposition_4: Optional[str] = None
    sub_disposition_5: Optional[str] = None
    call_back_disposition: Optional[str] = None
    custom_field_data: Optional[Any] = None
    remark: Optional[str] = None
    recording: Optional[str] = None
    disconnected_by: Optional[str] = None
    queue_wait_time: Optional[str] = None
    dtmfs: Optional[str] = None

    class Config:
        extra = "allow"


# =========================
# HELPERS
# =========================

def parse_datetime(value):
    if not value:
        return None

    try:
        return datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")
    except:
        return None


def parse_time(value):
    if not value:
        return None

    try:
        parts = str(value).split(":")

        if len(parts) == 3:
            return time(
                hour=int(parts[0]),
                minute=int(parts[1]),
                second=int(parts[2])
            )
    except:
        return None

    return None


RECORDING_KEYS = (
    "recording",
    "recording_url",
    "call_recording_url",
    "recording_path",
)


def _first_recording_url(section):
    if not isinstance(section, dict):
        return None

    for key in RECORDING_KEYS:
        value = section.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()

    return None


def extract_recording_url(payload):
    """
    Find the recording URL in a CDR webhook payload.

    Vendors send it at the top level, inside call_details/customer_details,
    or inside agent_details - handle all of those shapes.
    """
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except (ValueError, TypeError):
            return None

    if not isinstance(payload, dict):
        return None

    url = _first_recording_url(payload)
    if url:
        return url

    for section in ("call_details", "customer_details"):
        url = _first_recording_url(payload.get(section))
        if url:
            return url

    agents = payload.get("agent_details") or []
    if isinstance(agents, dict):
        agents = [agents]

    if isinstance(agents, list):
        for agent in agents:
            url = _first_recording_url(agent)
            if url:
                return url

    return None

def sec_to_hms(v):
    try:
        s = int(float(v))
    except (TypeError, ValueError):
        return None
    return f"{s // 3600:02d}:{(s % 3600) // 60:02d}:{s % 60:02d}"

# =========================
# WEBHOOK API
# =========================

@router.post("/cdr")
async def save_cdr(
    payload: CDRWebhookRequest = Body(...)
    ,
    db: Session = Depends(get_db4)
):

    try:

        data = payload.dict()

        # =========================
        # REQUEST LOG
        # =========================

        logger.info(f"Webhook Request: {json.dumps(data)}")

        query = text("""
            INSERT INTO cdr_webhook_logs (
                client_id,
                date_time,
                call_uuid,
                customer_name,
                customer_number,
                contact_unique_id,
                did_clid,
                created_on,
                campaign_name,
                queue_name,
                list_name,
                call_direction,
                call_status,
                agent_name,
                agent_username,
                agent_number,
                abandoned_on_agents,
                customer_call_setup_time,
                duration,
                total_call_duration,
                wrapup_time,
                total_hold_time,
                hold_time_detail,
                total_mute_time,
                mute_time_detail,
                agent_ringing_time,
                hangup_cause,
                hangup_cause_code,
                call_type,
                disposition,
                sub_disposition_1,
                sub_disposition_2,
                sub_disposition_3,
                sub_disposition_4,
                sub_disposition_5,
                call_back_disposition,
                custom_field_data,
                remark,
                recording,
                disconnected_by,
                queue_wait_time,
                dtmfs,
                call_start_time,
                call_end_time
            )
            VALUES (
                :client_id,
                :date_time,
                :call_uuid,
                :customer_name,
                :customer_number,
                :contact_unique_id,
                :did_clid,
                :created_on,
                :campaign_name,
                :queue_name,
                :list_name,
                :call_direction,
                :call_status,
                :agent_name,
                :agent_username,
                :agent_number,
                :abandoned_on_agents,
                :customer_call_setup_time,
                :duration,
                :total_call_duration,
                :wrapup_time,
                :total_hold_time,
                :hold_time_detail,
                :total_mute_time,
                :mute_time_detail,
                :agent_ringing_time,
                :hangup_cause,
                :hangup_cause_code,
                :call_type,
                :disposition,
                :sub_disposition_1,
                :sub_disposition_2,
                :sub_disposition_3,
                :sub_disposition_4,
                :sub_disposition_5,
                :call_back_disposition,
                :custom_field_data,
                :remark,
                :recording,
                :disconnected_by,
                :queue_wait_time,
                :dtmfs,
                :call_start_time,
                :call_end_time
            )
        """)

        call_details = data.get("call_details", {})
        customer_details = data.get("customer_details", {})
        agent_details = data.get("agent_details", [])

        agent = agent_details[0] if agent_details else {}

        values = {

            "client_id":
                data.get("client_id")
                or call_details.get("sme_id"),

            "date_time":
                parse_datetime(
                    data.get("date_time")
                    or call_details.get("start_date_time")
                ),

            "call_uuid":
                data.get("call_uuid")
                or call_details.get("session_id"),

            "customer_name":
                data.get("customer_name")
                or customer_details.get("customer_name"),

            "customer_number":
                data.get("customer_number")
                or customer_details.get("customer_number"),

            "contact_unique_id":
                data.get("contact_unique_id")
                or call_details.get("session_id"),

            "did_clid":
                data.get("did_clid")
                or call_details.get("longcode"),

            "created_on":
                parse_datetime(
                    data.get("created_on")
                    or call_details.get("start_date_time")
                ),

            "campaign_name":
                data.get("campaign_name")
                or call_details.get("flow_name"),

            "queue_name":
                data.get("queue_name")
                or call_details.get("queue_name"),

            "list_name":
                data.get("list_name"),

            "call_direction":
                data.get("call_direction")
                or call_details.get("call_direction"),

            "call_status":
                data.get("call_status")
                or customer_details.get("call_status")
                or call_details.get("overall_call_status"),

            "agent_name":
                data.get("agent_name")
                or agent.get("agent_name"),

            "agent_username":
                data.get("agent_username")
                or agent.get("agent_email"),

            "agent_number":
                data.get("agent_number")
                or agent.get("agent_mobile"),

            "abandoned_on_agents":
                data.get("abandoned_on_agents"),

            "customer_call_setup_time":
                data.get("customer_call_setup_time")
                or call_details.get("ringing_duration"),

            "duration":
                parse_time(data.get("duration"))
                if data.get("duration")
                else sec_to_hms(call_details.get("duration")),

            "total_call_duration":
                parse_time(data.get("total_call_duration"))
                if data.get("total_call_duration")
                else None,

            "wrapup_time":
                parse_time(data.get("wrapup_time"))
                if data.get("wrapup_time")
                else None,

            "total_hold_time":
                parse_time(data.get("total_hold_time"))
                if data.get("total_hold_time")
                else None,

            "hold_time_detail":
                parse_time(data.get("hold_time_detail"))
                if data.get("hold_time_detail")
                else None,

            "total_mute_time":
                parse_time(data.get("total_mute_time"))
                if data.get("total_mute_time")
                else None,

            "mute_time_detail":
                parse_time(data.get("mute_time_detail"))
                if data.get("mute_time_detail")
                else None,

            "agent_ringing_time":
                parse_time(data.get("agent_ringing_time"))
                if data.get("agent_ringing_time")
                else None,

            "hangup_cause":
                data.get("hangup_cause"),

            "hangup_cause_code":
                data.get("hangup_cause_code"),

            "call_type":
                data.get("call_type")
                or call_details.get("call_direction"),

            "disposition":
                data.get("disposition")
                or call_details.get("dispositions"),

            "sub_disposition_1":
                data.get("sub_disposition_1"),

            "sub_disposition_2":
                data.get("sub_disposition_2"),

            "sub_disposition_3":
                data.get("sub_disposition_3"),

            "sub_disposition_4":
                data.get("sub_disposition_4"),

            "sub_disposition_5":
                data.get("sub_disposition_5"),

            "call_back_disposition":
                data.get("call_back_disposition"),

            "custom_field_data":
                json.dumps(data),

            "remark":
                data.get("remark")
                or call_details.get("remarks"),

            "recording":
                extract_recording_url(data),

            "disconnected_by":
                data.get("disconnected_by")
                or call_details.get("disconnected_by"),

            "queue_wait_time":
                parse_time(data.get("queue_wait_time"))
                if data.get("queue_wait_time")
                else None,

            "dtmfs":
                data.get("dtmfs"),

            "call_start_time":
                parse_datetime(call_details.get("start_date_time")),

            "call_end_time":
                parse_datetime(call_details.get("end_date_time")),
        }

        db.execute(query, values)
        db.commit()

        logger.info(
            f"CDR Saved Successfully | UUID: {data.get('call_uuid')}"
        )

        return {
            "status": True,
            "message": "CDR saved successfully",
            "received_data": data
        }

    except Exception as e:

        db.rollback()

        logger.error(f"Webhook Error: {str(e)}")

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


################################# C2p Client Queue Helpers ########################

def split_c2p_campaign_queues(raw_value):
    """Convert registration_master.c2p_cdr_campaign value into a clean list of queue names."""
    if raw_value is None:
        return []

    if isinstance(raw_value, (list, tuple, set)):
        items = list(raw_value)
    else:
        items = str(raw_value).split(",")

    queues = []
    seen = set()

    for item in items:

        value = str(item).strip().strip("'").strip('"').strip()

        if not value:
            continue

        if value.lower() in ("null", "none", "nan"):
            continue

        key = value.lower()

        if key in seen:
            continue

        seen.add(key)
        queues.append(value)

    return queues


def get_client_c2p_queues(db, client_id):
    """
    Fetch the queue names configured for a client.

    Strategy:
      1. Try registration_master.c2p_cdr_campaign (preferred).
      2. If empty/null, derive prefix from company_name (e.g. "F1 INFO..." -> "F1")
         and match against cdr_webhook_logs.queue_name LIKE 'F1%'.
    """
    query = text("""
        SELECT c2p_cdr_campaign, company_name
        FROM registration_master
        WHERE company_id = :client_id
        LIMIT 1
    """)

    row = db.execute(query, {"client_id": client_id}).fetchone()

    if not row:
        return []

    configured_queues = split_c2p_campaign_queues(row[0])

    if configured_queues:
        return configured_queues

    # ✅ FALLBACK: c2p_cdr_campaign is empty
    company_name = (row[1] or "").strip().upper()

    if not company_name:
        return []

    # Take first token before space: "F1 INFO..." -> "F1"
    prefix = company_name.split()[0]

    if not prefix:
        return []

    fallback_query = text("""
        SELECT DISTINCT queue_name
        FROM cdr_webhook_logs
        WHERE queue_name LIKE :prefix
          AND queue_name IS NOT NULL
          AND queue_name != ''
          AND LOWER(queue_name) != 'null'
        ORDER BY queue_name
    """)

    fallback_rows = db.execute(
        fallback_query, {"prefix": f"{prefix}%"}
    ).fetchall()

    return [r[0] for r in fallback_rows if r[0]]


################################# C2p Report ########################
@router.get("/c2p_cdr_queues")
def c2p_cdr_queues(
    client_id: Optional[int] = Query(None),
    db: Session = Depends(get_db4)
):
    try:

        if client_id is not None:

            client_queues = get_client_c2p_queues(db, client_id)

            return {
                "status": True,
                "total": len(client_queues),
                "queues": client_queues
            }

        query = text("""
            SELECT DISTINCT queue_name
            FROM cdr_webhook_logs
            WHERE queue_name IS NOT NULL
              AND queue_name != ''
            ORDER BY queue_name
        """)

        result = db.execute(query).fetchall()

        queue_names = sorted({
            row[0].strip()
            for row in result
            if row[0]
               and row[0].strip()
               and row[0].strip().lower() != "null"
        })

        return {
            "status": True,
            "total": len(queue_names),
            "queues": queue_names
        }

    except Exception as e:
        return {
            "status": False,
            "message": str(e)
        }


# =====================================================
# API 2 : Get Records Using Date Filter + Queue Name
# =====================================================

@router.get("/c2p_cdr")
def c2p_cdr(
    start_date: date = Query(...),
    end_date: date = Query(...),
    queue_name: str = Query(None),
    client_id: Optional[int] = Query(None),
    db: Session = Depends(get_db4)
):
    try:

        base_query = """
            SELECT
                date_time,
                customer_name,
                customer_number,
                did_clid,
                created_on,
                duration,
                call_start_time,
                call_end_time,
                queue_name,
                call_direction,
                call_status,
                call_type,
                agent_name,
                agent_username,
                agent_number,
                customer_call_setup_time,
                disposition,
                sub_disposition_1,
                sub_disposition_2,
                sub_disposition_3,
                sub_disposition_4,
                sub_disposition_5,
                recording,
                remark,
                custom_field_data
            FROM cdr_webhook_logs
            WHERE DATE(date_time) BETWEEN :start_date AND :end_date
        """

        params = {
            "start_date": start_date,
            "end_date": end_date
        }

        if client_id is not None:

            client_queues = get_client_c2p_queues(db, client_id)

            if client_queues:
                base_query += " AND queue_name IN :client_queues"
                params["client_queues"] = client_queues
            else:
                base_query += " AND CAST(client_id AS UNSIGNED) = :client_id"
                params["client_id"] = client_id

        if queue_name:
            base_query += " AND queue_name = :queue_name"
            params["queue_name"] = queue_name

        base_query += " ORDER BY date_time DESC"

        query = text(base_query)

        if "client_queues" in params:
            query = query.bindparams(bindparam("client_queues", expanding=True))

        records = db.execute(query, params).mappings().all()

        data = []

        for record in records:
            row = dict(record)

            recording_url = row.get("recording")

            # ✅ Older rows were saved before agent_details.recording was read.
            # Recover it from the stored webhook payload for existing records.
            if not recording_url:
                recording_url = extract_recording_url(
                    row.get("custom_field_data")
                )
                if recording_url:
                    row["recording"] = recording_url

            row.pop("custom_field_data", None)

            if recording_url and "192.168.3.8" in recording_url:

                # Get the filename from the original recording URL
                filename = recording_url.rsplit("/", 1)[-1]

                # Extract date (YYYYMMDD) from filename
                filename_parts = filename.split("_")

                if len(filename_parts) > 1:
                    recording_date_raw = filename_parts[1].split("-")[0]

                    # Convert YYYYMMDD into YYYY/MM/DD
                    if len(recording_date_raw) == 8 and recording_date_raw.isdigit():
                        recording_date = (
                            f"{recording_date_raw[:4]}/"
                            f"{recording_date_raw[4:6]}/"
                            f"{recording_date_raw[6:8]}"
                        )

                        # Replace .wav with .mp3
                        if filename.lower().endswith(".wav"):
                            filename = filename[:-4] + ".mp3"

                        # Build Google Cloud Storage URL
                        row["recording"] = (
                            "https://storage.googleapis.com/"
                            "dialer_recordings_2026/vaishali/"
                            f"{recording_date}/{filename}"
                        )

            data.append(row)

        return {
            "status": True,
            "start_date": str(start_date),
            "end_date": str(end_date),
            "queue_name": queue_name,
            "total_records": len(records),
            "data": data
        }

    except Exception as e:
        return {
            "status": False,
            "message": str(e)
        }