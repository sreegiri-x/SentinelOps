import io
import textwrap
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import select
from .models import Activity, SigmaRule, Techniques


def enrich(session, data):
    alert = data["alert"]
    mappings = {}
    if alert["rule"] == "SSH_FAILURE_BURST":
        mappings["T1110"] = "Brute Force · Credential Access (possible)"
    if alert["rule"].startswith("SIGMA_"):
        rule = session.get(SigmaRule, alert["rule"][6:])
        if rule:
            mappings.update({i: "Sigma tag" for i in rule.spec["ids"]})
    for ids in session.scalars(select(Techniques.ids).where(Techniques.event_id.in_(alert["evidence"]))):
        for ident in ids:
            mappings.setdefault(ident, "Wazuh rule")
    data["techniques"] = [{"id": k, "label": v, "url": "https://attack.mitre.org/techniques/" +
                           k.replace(".", "/") + "/"} for k, v in sorted(mappings.items())]
    items = [{"time": e["timestamp"], "category": "Evidence", "text": e["message"],
              "detail": f"{e['source']} · {e['kind']} · {e['ip'] or 'no IP'} · {e['user'] or 'no user'}",
              "id": e["id"]} for e in data["events"]]
    items.append({"time": alert["timestamp"], "category": "Detection", "text": alert["explanation"],
                  "detail": alert["rule"]})
    for action in session.scalars(select(Activity).where(
            Activity.incident_id == alert["id"]).order_by(Activity.id)):
        items.append({"time": action.timestamp, "category": "Status", "text": action.change,
                      "detail": action.actor})
    for note in data["incident"]["notes"]:
        items.append({"time": note["timestamp"], "category": "Note", "text": note["text"],
                      "detail": note.get("actor", "local")})
    data["timeline"] = sorted(items, key=lambda item: item["time"])
    return data


def pdf(data):
    stream = io.BytesIO()
    page = Canvas(stream, pagesize=(595, 842))
    page.setTitle("SentinelOps incident report")
    alert = data["alert"]

    def header():
        page.setFillColorRGB(.06, .15, .2)
        page.rect(0, 772, 595, 70, fill=1, stroke=0)
        page.setFillColorRGB(1, 1, 1)
        page.setFont("Helvetica-Bold", 17)
        page.drawString(38, 799, "SentinelOps   /   Incident report")
        page.setFont("Helvetica", 10)
        page.drawRightString(555, 800, f"UTC    /    {page.getPageNumber()}")
        page.setFillColorRGB(.25, .32, .38)
        page.drawString(38, 27, "Restricted   /   Synthetic or authorized evidence   /   See JSON for original text")
        return 742

    y = header()

    def write(value, bold=False):
        nonlocal y
        # Keep log text literal. Escape unsupported code points instead of dropping evidence.
        value = value.replace(" · ", " | ").encode("ascii", "backslashreplace").decode()
        for line in textwrap.wrap(value, width=82, replace_whitespace=True) or [""]:
            if y < 60:
                page.showPage()
                y = header()
            page.setFillColorRGB(*((.02, .35, .36) if bold else (.09, .15, .19)))
            page.setFont("Courier-Bold" if bold else "Courier", 10)
            page.drawString(38, y, line)
            y -= 14
        y -= 4

    write(f"{alert['asset']}  /  {alert['status']}  /  Score {alert['score']}/100", True)
    write("Incident " + alert["id"])
    write("ATT&CK context", True)
    for entry in data["techniques"]:
        write(entry["id"] + "  " + entry["label"])
    if not data["techniques"]:
        write("No technique attributed")
    write("Timeline", True)
    for item in data["timeline"]:
        write(item["time"] + "  " + item["category"] + "  " + item["detail"], True)
        write(item["text"])
        if "id" in item:
            write("Event " + item["id"])
    page.save()
    return stream.getvalue()
