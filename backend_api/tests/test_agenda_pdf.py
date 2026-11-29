from datetime import date, time
from pathlib import Path
import pdf.agenda_pdf as agenda_pdf
from pdf.agenda_pdf import AgendaPdf
from pdf.header_rules import extract_meeting_info
from models import Location

#=====================================================================#
#============================ Fakes ==============================#

# A real agenda's page 1, so manual extraction has values to fall back on
sampleText = (Path(__file__).parent / "agenda_samples" / "oshtemo/township-board-2026-10-27.txt").read_text(encoding="utf8")
manualInfo = extract_meeting_info(sampleText)
manualLocation = Location(street="7275 W. Main Street", city="Kalamazoo", state="MI", zip="49009")  # Its "7275 W. Main Street, Kalamazoo, MI 49009" split

# What the AI gives when every field passes its check (time and location differ from manual extraction)
aiInfo = {"date": date(2026, 10, 27), "time": time(18, 0), "location": "Township Hall", "summary": "Budget vote.", "rejected": []}
aiLocation = Location(venue="Township Hall")

# Make the PDF's text and the AI's answer fixed for this test only (no download, no API call)
def use_fakes(monkeypatch, pdfText, aiResult):
    def fake_text(self):
        return pdfText
    def fake_ai(text, url):
        return aiResult
    monkeypatch.setattr(AgendaPdf, "extract_text", fake_text)
    monkeypatch.setattr(agenda_pdf, "extract_with_ai", fake_ai)

#=====================================================================#
#============================ Meeting info ==============================#

class TestMeetingInfo:
    # The AI's answer is used as is when every field passes
    def test_uses_ai(self, monkeypatch):
        use_fakes(monkeypatch, sampleText, aiInfo)
        info = AgendaPdf("test.pdf").meeting_info()
        assert info == {"date": date(2026, 10, 27), "location": aiLocation, "time": time(18, 0), "summary": "Budget vote."}

    # The AI fails: manual extraction fills every field, with no summary
    def test_ai_failed(self, monkeypatch):
        use_fakes(monkeypatch, sampleText, None)
        info = AgendaPdf("test.pdf").meeting_info()
        assert info["date"] == manualInfo["date"]
        assert info["location"] == manualLocation
        assert info["time"] == manualInfo["time"]
        assert info["summary"] is None

    # One AI field fails its check: manual extraction fills only that field
    def test_rejected_field(self, monkeypatch):
        rejectedTime = aiInfo.copy()
        rejectedTime["time"] = None
        rejectedTime["rejected"] = ["time"]
        use_fakes(monkeypatch, sampleText, rejectedTime)
        info = AgendaPdf("test.pdf").meeting_info()
        assert info["time"] == manualInfo["time"]
        assert info["location"] == aiLocation
        assert info["summary"] == "Budget vote."

    # The AI leaves a field empty: manual extraction fills it
    def test_empty_field(self, monkeypatch):
        noLocation = aiInfo.copy()
        noLocation["location"] = None
        use_fakes(monkeypatch, sampleText, noLocation)
        info = AgendaPdf("test.pdf").meeting_info()
        assert info["location"] == manualLocation
        assert info["time"] == time(18, 0)

    # A PDF that can't be downloaded or read gives None
    def test_unreadable_pdf(self, monkeypatch):
        use_fakes(monkeypatch, None, aiInfo)
        assert AgendaPdf("test.pdf").meeting_info() is None

#=====================================================================#
