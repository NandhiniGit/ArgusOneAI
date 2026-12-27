"""T03: the lights board. A light is on when the part ran live in the latest run."""
CREW = {
    "Command": {"T01": "Solution Architect", "T02": "Git Strategist", "T03": "Project Manager"},
    "Scouts": {"T04": "The Newshound", "T05": "The Speed Reader", "T06": "The Badge Checker",
               "T07": "The Ticker Watcher"},
    "Librarians": {"T08": "The Archivist", "T09": "The Indexer", "T10": "The Truth Fetcher",
                   "T11": "The Link Finder"},
    "Detectives": {"T12": "The Mastermind", "T13": "The Claim Hunter", "T14": "The Lie Detector",
                   "T15": "The Digger"},
    "Bouncers": {"T16": "The Shield", "T17": "The Doorkeeper", "T18": "The Big Red Button",
                 "T19": "The Fact Cop"},
    "Showrunners": {"T20": "The Risk Dial", "T21": "The Storyteller", "T22": "The Narrator",
                    "T23": "The Stage Designer"},
}


def lights(trace: list[dict], ui: bool = False) -> list[dict]:
    """T01 needs a finished run; T02 and T03 are judged by people, not by code."""
    latest = {t["node"].split("_")[0].upper(): t["status"] for t in trace}
    if "T22" in latest:
        latest["T01"] = "live" if "live" in latest.values() else "sample"
    if ui:
        latest["T23"] = "live"
    return [{"squad": squad, "part": part, "name": name,
             "status": "manual" if part in ("T02", "T03") else latest.get(part, "not run")}
            for squad, parts in CREW.items() for part, name in parts.items()]
