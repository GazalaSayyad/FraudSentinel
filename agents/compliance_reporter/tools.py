"""
agents/compliance_reporter/tools.py
Elasticsearch tools for the Compliance Reporter agent.
Covers SAR filing and case retrieval for regulatory compliance.
"""

from shared.es_client import get_es


def get_fraud_case(case_id: str) -> dict:
    """
    Retrieve a fraud case by ID for SAR generation.

    Args:
        case_id: The case ID (e.g. 'CASE-AB12CD34')

    Returns:
        Complete fraud case record.
    """
    try:
        return get_es().get(index="fs-fraud-cases", id=case_id)["_source"]
    except Exception as e:
        return {"error": str(e)}


def get_all_open_cases() -> dict:
    """
    Retrieve all open fraud cases ordered by risk score descending.
    Use this for dashboard and daily compliance review.

    Returns:
        List of open cases and total count.
    """
    r = get_es().search(index="fs-fraud-cases", body={
        "query": {"term": {"status": "OPEN"}},
        "sort":  [{"risk_score": {"order": "desc"}}],
        "size":  20,
    })
    cases = [h["_source"] for h in r["hits"]["hits"]]
    return {"open_cases": cases, "count": len(cases)}


def file_sar_report(case_id: str, sar_text: str, sar_reference: str) -> dict:
    """
    File a Suspicious Activity Report — save it to the case record in Elasticsearch.

    Args:
        case_id: The fraud case to link the SAR to
        sar_text: The complete SAR narrative (FinCEN-format)
        sar_reference: The SAR reference number (e.g. 'SAR-2025-CASE-AB12CD34')

    Returns:
        Confirmation of SAR filing.
    """
    get_es().update(index="fs-fraud-cases", id=case_id, body={"doc": {
        "sar_filed":     True,
        "sar_reference": sar_reference,
        "sar_text":      sar_text,
        "status":        "SAR_FILED",
    }})
    return {"case_id": case_id, "sar_reference": sar_reference, "filed": True}
