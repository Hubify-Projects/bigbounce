#!/usr/bin/env python3
"""Post an external verdict through BigBounce's authorized Supabase writer."""
import json
import sys

from supabase_review_client import call_review_rpc


def main():
    slug, label, received, date, recommendation, major, minor, notes, pdf = sys.argv[1:]
    body = {"p_paper_slug": slug, "p_reviewer_label": label, "p_received_at": received,
            "p_review_date": date, "p_recommendation": recommendation, "p_major_count": float(major),
            "p_minor_count": float(minor), "p_notes": notes, "p_pdf_url": pdf}
    receipt = call_review_rpc("post_review_verdict", body)
    if (not isinstance(receipt, dict) or type(receipt.get("review_id")) is not int
            or type(receipt.get("readiness_cap")) is not int
            or type(receipt.get("wave_changed")) is not bool):
        raise ValueError("Invalid Supabase verdict receipt. Verify the existing review before retrying.")
    print(json.dumps(receipt))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        sys.exit(str(error))
