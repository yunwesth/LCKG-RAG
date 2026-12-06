"""POC P3 runner (charts/chart-poc-plan.md): measure the keyword detector on fixed sentence sets.
Run from the repo root: .venv/bin/python charts/scripts/poc_p3_run.py
Pass: >= 27 of the 30+ pie requests are "pie"; 0 of the non-chart sentences are "pie" or "other_chart".
Other-chart requests are recorded; one that is classified "pie" counts as a failure."""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
from poc_detector import classify  # noqa: E402

PIE = [
    "Show a pie chart of the mastery bands for Algebra 1 (3) with Smith0010.",
    "Show me a pie chart of how Algebra 1 (3) is doing.",
    "Draw a pie chart for S.ID.B.6 in Algebra 1 (3) with Smith0010.",
    "Can you draw a pie chart of the bands for Physics (5)?",
    "Pie chart for Algebra 1 (3) please.",
    "Pie chart of mastery for Engineering Design (4)",
    "I want a pie chart of Algebra 1 (1) taught by Smith0001.",
    "Give me a pie graph of Algebra 1 (3).",
    "Show the mastery bands as a pie.",
    "Show how Algebra 1 (3) is doing as a pie chart.",
    "Visualize the bands for Physics (5) as a pie.",
    "Make a pie chart showing mastered, near and not yet for Algebra 1 (3).",
    "Please create a pie chart of Algebra 1 (3) with Smith0010.",
    "Could you put that in a pie chart?",
    "Draw that as a pie chart.",
    "Draw that as a pie.",
    "Turn this into a pie chart.",
    "Can I see a pie chart for A.REI.B.3 in Algebra 1 (3)?",
    "Generate a pie chart for each standard in Algebra 1 (3).",
    "Display the band split for Physics (5) in a pie chart.",
    "Pie graph of the class summary for Algebra 1 (3) with Smith0010",
    "What does the class look like as a pie chart? Algebra 1 (3).",
    "Show me Algebra 1 (3) mastery bands in pie chart form.",
    "Chart the mastery bands for Algebra 1 (3) as a pie.",
    "I'd like a pie chart for each standard Physics (5) covers.",
    "Show a pie chart: how many students are mastered, near and not yet in Algebra 1 (3)?",
    "Could you give me a pie chart of Engineering Design (4)?",
    "Please show a pie for Algebra 1 (3).",
    "Pie chart please, for Algebra 1 (3) with Smith0010.",
    "Show me pie charts of every standard for Algebra 1 (3).",
    "Draw me a pie chart of how my class Algebra 1 (3) is doing on S.ID.B.6.",
    "Make this a pie chart.",
    "Can you show the bands as a pie chart for Smith0010's Algebra 1 (3)?",
    "Split the class into mastered, near and not yet in a pie chart for Algebra 1 (3).",
]
OTHER = [
    "Show a bar chart of the bands for Algebra 1 (3).",
    "Draw a line graph of Algebra 1 (3) over the marking periods.",
    "Plot the trend for Algebra 1 (3).",
    "Graph this.",
    "Make a bar graph of the mastery bands in Physics (5).",
    "Can you draw a line chart for Jane0003 Doe0003?",
    "Show me a histogram of the scores in Algebra 1 (3).",
    "Create a scatter plot of scores for Algebra 1 (3).",
    "I want a bar chart of the standards for Physics (5).",
    "Chart this for me.",
    "Plot the progress of Jane0003 Doe0003.",
    "Draw the mastery bands as a bar chart.",
    "Give me a graph of Algebra 1 (3).",
    "Visualize the class trend for Algebra 1 (3) as a line graph.",
    "Show a donut chart of the bands for Algebra 1 (3).",
    "Display the scores in a column chart.",
    "Bar chart of mastery for Engineering Design (4).",
    "Show me a chart of how Algebra 1 (3) is doing.",
]
# curriculum sentences that contain chart words but ask nothing to be drawn
CURRICULUM_CHART_WORDS = [
    "What should students know before making a scatter plot?",
    "Which standard covers scatter plots, S.ID.B.6?",
    "What are the prerequisites for graphing linear equations?",
    "What comes before 6.SP.B.4 (dot plots and histograms)?",
    "Explain how students learn to read a line plot.",
    "What should students know before using a number line to add fractions?",
    "Which standards use a bar model for word problems?",
    "What lessons teach students to use a bar model?",
    "What do students need before comparing fractions with a pie model?",
    "Which standard asks students to cut a pie into equal parts?",
    "What should a student know before reading a pie chart?",
    "What is 8.SP.A.1 about scatter plots?",
    "Which grade introduces bar graphs?",
    "What comes after line plots in Texas?",
    "What should students learn before interpreting a histogram?",
    "Where do students learn to graph a line from an equation?",
    "Which lessons cover drawing a picture graph?",
    "What prerequisites does 3.MD.B.3 have for bar graphs?",
    "Explain the standard on box plots for Multi-State.",
    "Show me what students should know before graphing quadratic functions.",
    "Show me the standards about line plots in grade 5.",
    "What should a student learn before plotting points on a coordinate plane?",
    "Which standards teach students to make a pie chart from data?",
    "Which standards ask students to draw a pie chart?",
    "How do students compare 1/2 of a pie to 1/4 of a pie?",
]


# second pass, written after the first run's failures: sentences the detector was not tuned on
HELDOUT_PIE = [
    "Could you draw the Algebra 1 (3) bands as a pie for me?",
    "Show me a pie chart for each standard in Physics (5) please.",
    "Pie chart: mastery of S.ID.B.6 in Algebra 1 (3) with Smith0010.",
    "Make a pie chart for the students in Engineering Design (4) who are not yet mastered.",
    "Can I get that as a pie chart?",
    "Display a pie chart of the reteach standards for Algebra 1 (3).",
]
HELDOUT_NONE = [
    "Which lessons ask students to create a bar graph?",
    "Which standards teach students to draw a line plot?",
    "What should students know before they make a pie chart of survey data?",
    "Which standards have students show a number line with fractions?",
    "Show me what students learn about circle graphs in grade 6.",
    "Explain how a pie chart is used to compare parts of a whole in 6.RP.A.3.",
]


# third pass, written after the second pass's failure: again sentences the detector was not tuned on
THIRD_PIE = [
    "Can you make a pie chart of Algebra 1 (3) for me?",
    "Show students in Physics (5) as a pie chart of mastery bands.",
    "Draw me a pie of the bands in Engineering Design (4).",
    "I need a pie chart for S.ID.B.6 in Algebra 1 (3).",
]
THIRD_NONE = [
    "What do kids need to know before they draw a pie chart?",
    "Which grade 6 standard has students make a bar graph?",
    "Why do teachers use a pie chart to teach fractions?",
    "What should students know about line graphs before 8.F.B.4?",
    "Which standards cover how to read a pie chart?",
]


# fourth pass (limits found after P3 passed): requests that mention students, and questions / how-to sentences.
# Measured BEFORE the sentence-frame fix: requests 15/16, questions 8 of 16 wrongly classified.
FOURTH_PIE = [
    "Have the students shown as a pie chart.",
    "Show the students in Algebra 1 (3) as a pie chart.",
    "Make a pie chart of how the students are doing in Algebra 1 (3).",
    "Can you show how the students did in Physics (5) as a pie chart?",
    "Draw a pie chart of what students have mastered in Algebra 1 (3).",
    "Show a pie chart of students who are not yet mastered in Physics (5).",
    "Make a pie chart so I can see how they are doing in Algebra 1 (3).",
    "Give me a pie chart of how students did on S.ID.B.6.",
    "Please make students' mastery bands into a pie chart.",
    "Draw a pie chart; students in Algebra 1 (3) are the class.",
    "Pie chart: students to review in Algebra 1 (3).",
    "Show me a pie chart of the students to reteach in Algebra 1 (3).",
    "Make a pie chart for the students she teaches in Algebra 1 (3).",
    "Make a pie chart of which students need help in Physics (5).",
    "Can you graph students' bands in a pie?",
    "Plot a pie chart for kids in Physics (5).",
]
FOURTH_NONE = [
    "How do you make a pie chart in Excel?",
    "Explain how to draw a pie chart.",
    "What is a pie chart used for?",
    "What's the difference between a bar graph and a pie chart?",
    "Why would a teacher show a pie chart to a class?",
    "Show me the standards where students make a pie chart.",
    "Which lessons have students draw a pie?",
    "Is there a standard where kids make bar graphs?",
    "What does the teacher need to know to draw a pie chart?",
    "Do the lessons show a pie chart for fractions?",
    "Which standards say to make a pie chart?",
    "Can students make a pie chart from survey data in 6.SP?",
    "Which worksheet asks them to graph a line?",
    "What should I know before I make a pie chart in class?",
    "Tell me how to plot a graph of y = 2x.",
    "Which standards use a bar graph to show data?",
]
# fifth pass: written after the fix, never run against the detector before
FIFTH_PIE = [
    "Could you chart the bands for Algebra 1 (3) as a pie?",
    "What would Algebra 1 (3) look like in a pie chart?",
    "How is Algebra 1 (3) doing? Show a pie chart.",
    "Pie chart of the near-mastery standards, Physics (5).",
    "Show me how students in Engineering Design (4) are split across the bands in a pie chart.",
    "Turn the mastery bands for Algebra 1 (3) into a pie chart.",
    "Is it possible to see Algebra 1 (3) as a pie chart?",
    "Give me the class summary for Algebra 1 (3) and draw a pie chart for it.",
]
FIFTH_NONE = [
    "Which units teach how to build a pie chart?",
    "Can a pie chart show change over time?",
    "Is a pie chart or a bar graph better for 6.SP.B.4?",
    "What do I need to teach before students make dot plots?",
    "Does 7.SP.C.8 require a tree diagram?",
    "When do students first see a pie chart?",
    "Show me the lesson plan for graphing inequalities.",
    "Where can I find a worksheet where students draw a bar graph?",
]


def literal(path: Path, name: str):
    """Read a module-level list literal without importing the module (it imports the Ollama client)."""
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def last_user(messages: list[dict]) -> str:
    return [m["content"] for m in messages if m["role"] == "user"][-1]


def run(label: str, sentences: list[str], want: str | set[str]) -> dict:
    got = [(s, classify(s)) for s in sentences]
    ok = [g for g in got if (g[1] == want if isinstance(want, str) else g[1] in want)]
    wrong = [g for g in got if g not in ok]
    print(f"{label}: {len(ok)}/{len(got)} as expected")
    for s, c in wrong:
        print(f"   WRONG ({c}): {s}")
    return {"set": label, "total": len(got), "ok": len(ok), "wrong": [{"text": s, "got": c} for s, c in wrong]}


def main() -> None:
    evals = [json.loads(line) for line in (ROOT / "evals" / "eval_set.jsonl").read_text().splitlines() if line.strip()]
    c1 = ROOT / "studentAnalytics" / "scripts" / "poc_c1.py"
    c1_student = [row[0] for row in literal(c1, "STUDENT")]
    c1_curriculum = literal(c1, "CURRICULUM")
    out = [
        run("pie requests", PIE, "pie"),
        run("other-chart requests (a 'pie' answer is a failure)", OTHER, {"other_chart"}),
        run("eval set last questions (must be none)", [last_user(e["messages"]) for e in evals], "none"),
        run("C1 student questions (must be none)", c1_student, "none"),
        run("C1 curriculum questions (must be none)", c1_curriculum, "none"),
        run("curriculum sentences with chart words (must be none)", CURRICULUM_CHART_WORDS, "none"),
        run("second pass: new pie requests", HELDOUT_PIE, "pie"),
        run("second pass: new curriculum sentences (must be none)", HELDOUT_NONE, "none"),
        run("third pass: new pie requests", THIRD_PIE, "pie"),
        run("third pass: new curriculum sentences (must be none)", THIRD_NONE, "none"),
        run("fourth pass: requests that mention students", FOURTH_PIE, "pie"),
        run("fourth pass: questions and how-to (must be none)", FOURTH_NONE, "none"),
        run("fifth pass (untouched): new pie requests", FIFTH_PIE, "pie"),
        run("fifth pass (untouched): new non-requests (must be none)", FIFTH_NONE, "none"),
    ]
    pie_ok = out[0]["ok"]
    false_pos = sum(o["total"] - o["ok"] for o in out[2:6])
    other_as_pie = sum(1 for w in out[1]["wrong"] if w["got"] == "pie")
    print(f"\nPASS pie recall: {pie_ok}/{out[0]['total']} (need 27 of 30+)")
    print(f"PASS false positives on non-chart sets: {false_pos} (need 0)")
    print(f"other-chart requests classified as pie: {other_as_pie} (need 0); recorded as other_chart: {out[1]['ok']}/{out[1]['total']}")
    (ROOT / "charts" / "POC3-raw.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
