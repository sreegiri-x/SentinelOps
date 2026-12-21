"""Exercise an isolated synthetic CI instance before and after recreation."""
import argparse

import httpx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["seed", "verify"])
    phase = parser.parse_args().phase
    with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False) as client:
        client.get("/").raise_for_status()
        if phase == "seed":
            assert client.get("/api/dashboard").json()["counts"]["events"] == 0
            result = client.post("/api/demo", json={}).raise_for_status().json()
            assert result == {"inserted": 12, "duplicates": 0, "alerts_created": 4}
        alerts = client.get("/api/alerts").raise_for_status().json()["items"]
        assert len(alerts) == 4
        burst = next(a for a in alerts if a["rule"] == "SSH_FAILURE_BURST")
        path = "/api/incidents/" + burst["id"]
        note = "Synthetic CI persistence check"
        if phase == "seed":
            client.patch(path, json={"status": "investigating", "note": note}).raise_for_status()
        report = client.get(path + "/report").raise_for_status().json()
        assert report["incident"]["status"] == report["alert"]["status"] == "investigating"
        assert [n["text"] for n in report["incident"]["notes"]] == [note]
        assert len(report["events"]) == 5
        assert report["techniques"][0]["id"] == "T1110"
        assert report["timeline"][-1]["text"] == note
        assert client.get(path + "/report.pdf").content.startswith(b"%PDF")
        print(f"Persistence check passed ({phase})")


if __name__ == "__main__":
    main()
