#!/usr/bin/env python3
"""Generate a synthetic fill of the nv-live serving schema, with clear, readable trends (not pure noise).

    python3 generator/generate.py > fill.sql
    psql -X -d nv_live_synthetic -f schema/001_schema.sql -f schema/002_reference_rows.sql -f fill.sql

Every person, id and score is invented. Standard codes follow public state-standard formats; their descriptions and
catalog fields are illustrative. Same --seed gives the same output.

How scores are made (see README "Trends built in"):
  * Each teacher gets a PROFILE: the share of questions their classes answer correctly, drawn from 65-95% with a peak
    at 80-90%. Each class (section) is the teacher's profile, sometimes a step up or down.
  * Each standard has a district-wide difficulty: one "hard" standard per course (-10 points) and one "easy" one (+5).
  * Growth: work in September is about 7 points below the profile, rising to 5 above it by early February, so
    cumulative mastery climbs from snapshot to snapshot and the Current snapshot sits near the profile.
  * A class's target for a standard on a date is clipped to 62-97%.
  * A student answers a question correctly unless they "guess": guess share g = (1 - p) / 0.75, so with 4 choices the
    expected accuracy is 1 - 0.75 g = p. p is the class target plus the student's own offset (a few strong and a few
    struggling students in every class).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict

# ------------------------------------------------------------------------------------------------ fixed vocabulary
SCHOOL_YEAR_START = dt.date(2026, 9, 8)
SY, SY_SHORT = "2026-2027", "2026-27"
MARKING_PERIODS = [("MP1", dt.date(2026, 11, 13)), ("MP2", dt.date(2027, 1, 29)),
                   ("MP3", dt.date(2027, 4, 16)), ("MP4", dt.date(2027, 6, 18))]
FIRST_ASSESSMENT = dt.date(2026, 9, 25)
ASSESSMENT_EVERY_DAYS = 18
GROWTH_START, GROWTH_END, GROWTH_DAYS = -0.07, 0.05, 150   # -7 points on day 0 rising to +5 by day 150 (early Feb)

# teacher profiles: (share correct, weight)  -> peak at 80-90%
PROFILES = [(0.95, 12), (0.90, 22), (0.85, 26), (0.80, 20), (0.75, 10), (0.70, 7), (0.65, 3)]
SECTION_STEP = [-0.05, 0, 0, 0, 0.05]
HARD, EASY = -0.10, 0.05
CLASS_MIN, CLASS_MAX = 0.62, 0.97
SCHOOL_TILT = [0.015, -0.015, 0.01, -0.01]           # school 1, 2, ...: a small, steady difference between schools
STUDENT_GROUPS = [(-0.12, 0.08), (0.06, 0.10)]    # (offset, share): struggling and strong students; the rest ~N(0, 4)

AREAS = ["English", "Mathematics", "Science", "Social Studies", "World Languages", "Visual Arts", "Music",
         "Physical Education / Health", "Technology / Engineering", "Business Education", "Special Education"]

FW = {"ela": "NJSLS English Language Arts (2023)", "math": "NJSLS Mathematics (2023)", "sci": "NJSLS Science (2020)",
      "ss": "NJSLS Social Studies (2020)", "clks": "NJSLS Career Readiness, Life Literacies and Key Skills (2020)",
      "cs": "NJSLS Computer Science and Design Thinking (2020)", "hpe": "NJSLS Health and Physical Education (2020)",
      "math_old": "NJSLS Mathematics (2016)"}

# course: (code, name, area, grade(s), fw, kind, [(standard code, description), ...])
#   kind: core (one per grade) | elective (grades 10-12 choose one) | none (no assessments)
COURSES = [
    ("ENG9", "English 9", "English", [9], "ela", "core", [
        ("RL.CR.9-10.1", "Cite strong textual evidence to support analysis of a literary text"),
        ("RL.CI.9-10.2", "Determine a theme of a literary text and analyze its development"),
        ("RI.CI.9-10.2", "Determine a central idea of an informational text and analyze its development"),
        ("W.AW.9-10.1", "Write arguments to support claims using valid reasoning and sufficient evidence"),
        ("L.VL.9-10.2", "Determine the meaning of unknown words using context and word parts"),
        ("SL.PE.9-10.1", "Participate in collaborative discussions, building on others' ideas")]),
    ("ENG10", "English 10", "English", [10], "ela", "core", [
        ("RL.CR.9-10.1", "Cite strong textual evidence to support analysis of a literary text"),
        ("RL.IT.9-10.3", "Analyze how complex characters develop and advance the plot or theme"),
        ("RI.TS.9-10.4", "Analyze how an author's ideas are developed by sentences, paragraphs or sections"),
        ("W.IW.9-10.2", "Write informative texts to examine and convey complex ideas clearly"),
        ("L.VL.9-10.2", "Determine the meaning of unknown words using context and word parts"),
        ("RI.AA.9-10.7", "Evaluate the argument and specific claims in an informational text")]),
    ("ENG11", "English 11", "English", [11], "ela", "core", [
        ("RL.CR.11-12.1", "Cite thorough textual evidence, including where the text leaves matters uncertain"),
        ("RL.CI.11-12.2", "Determine two or more themes of a text and analyze how they interact"),
        ("RI.CT.11-12.8", "Analyze foundational documents for their themes, purposes and rhetorical features"),
        ("W.AW.11-12.1", "Write arguments that establish the significance of precise claims"),
        ("W.RW.11-12.7", "Conduct sustained research projects to answer a question or solve a problem"),
        ("L.KL.11-12.2", "Apply knowledge of language to make effective choices for meaning or style")]),
    ("ENG12", "English 12", "English", [12], "ela", "core", [
        ("RL.CR.11-12.1", "Cite thorough textual evidence, including where the text leaves matters uncertain"),
        ("RL.MF.11-12.6", "Analyze multiple interpretations of a story, drama or poem"),
        ("RI.AA.11-12.7", "Delineate and evaluate the reasoning in seminal texts"),
        ("W.IW.11-12.2", "Write informative texts that convey complex ideas through effective organization"),
        ("W.WP.11-12.4", "Develop and strengthen writing by planning, revising and editing"),
        ("SL.PI.11-12.4", "Present information so listeners can follow the line of reasoning")]),
    ("ALG1", "Algebra 1", "Mathematics", [9], "math", "core", [
        ("A.SSE.A.1", "Interpret expressions that represent a quantity in terms of its context"),
        ("A.CED.A.1", "Create equations and inequalities in one variable and use them to solve problems"),
        ("A.REI.B.3", "Solve linear equations and inequalities in one variable"),
        ("F.IF.B.4", "Interpret key features of graphs and tables of a function in context"),
        ("F.LE.A.1", "Distinguish between situations modeled with linear and exponential functions"),
        ("S.ID.B.6", "Represent data on two quantitative variables on a scatter plot and fit a function"),
        ("A.REI.3", "Solve linear equations and inequalities in one variable (earlier code)")]),
    ("GEO", "Geometry", "Mathematics", [10], "math", "core", [
        ("G.CO.A.1", "Know precise definitions of angle, circle, perpendicular and parallel lines"),
        ("G.CO.B.6", "Use rigid motions to transform figures and predict their effect"),
        ("G.SRT.B.5", "Use congruence and similarity criteria to solve problems and prove relationships"),
        ("G.SRT.C.8", "Use trigonometric ratios and the Pythagorean Theorem to solve right triangles"),
        ("G.C.A.2", "Identify and describe relationships among inscribed angles, radii and chords"),
        ("G.GPE.B.4", "Use coordinates to prove simple geometric theorems algebraically")]),
    ("ALG2", "Algebra 2", "Mathematics", [11], "math", "core", [
        ("A.APR.B.3", "Identify zeros of polynomials and use them to sketch a graph"),
        ("A.REI.A.2", "Solve rational and radical equations in one variable"),
        ("F.IF.C.7.B", "Graph square root, cube root and piecewise-defined functions"),
        ("F.BF.B.3", "Identify the effect on a graph of replacing f(x) by f(x) + k, k f(x), f(kx) and f(x + k)"),
        ("F.LE.A.4", "Express exponential models as logarithms and evaluate them"),
        ("S.IC.A.1", "Understand statistics as a process for making inferences about a population")]),
    ("PREC", "Precalculus", "Mathematics", [12], "math", "core", [
        ("F.TF.A.2", "Explain how the unit circle extends trigonometric functions to all real numbers"),
        ("F.TF.B.5", "Choose trigonometric functions to model periodic phenomena"),
        ("F.IF.C.7.E", "Graph exponential, logarithmic and trigonometric functions, showing key features"),
        ("F.BF.B.4", "Find inverse functions"),
        ("N.CN.A.1", "Know there is a complex number i such that i squared = -1"),
        ("A.APR.D.6", "Rewrite simple rational expressions in different forms")]),
    ("BIO", "Biology", "Science", [9], "sci", "core", [
        ("HS-LS1-1", "Explain how the structure of DNA determines the structure of proteins"),
        ("HS-LS1-2", "Model the hierarchical organization of interacting systems in organisms"),
        ("HS-LS2-1", "Explain factors affecting the carrying capacity of ecosystems"),
        ("HS-LS3-1", "Ask questions about the role of DNA and chromosomes in coding traits"),
        ("HS-LS4-2", "Explain the process of evolution by natural selection"),
        ("HS-LS1-5", "Model how photosynthesis transforms light energy into stored chemical energy")]),
    ("CHEM", "Chemistry", "Science", [10], "sci", "core", [
        ("HS-PS1-1", "Predict properties of elements from the patterns of electrons in atoms"),
        ("HS-PS1-2", "Explain the outcome of a simple chemical reaction from atomic structure"),
        ("HS-PS1-5", "Explain the effects of temperature and concentration on reaction rate"),
        ("HS-PS1-7", "Use mathematical representations to support conservation of mass in reactions"),
        ("HS-PS3-1", "Model the change in energy of a system from energy flows in and out"),
        ("HS-PS1-9", "Balance equations for combustion reactions (local code)")]),
    ("PHYS", "Physics", "Science", [11], "sci", "core", [
        ("HS-PS2-1", "Analyze data supporting Newton's second law of motion"),
        ("HS-PS2-2", "Show that total momentum is conserved when there is no net force"),
        ("HS-PS3-2", "Model energy at the macroscopic scale as motion and relative position of particles"),
        ("HS-PS4-1", "Relate the frequency, wavelength and speed of waves"),
        ("HS-ETS1-2", "Design a solution to a complex problem by breaking it into smaller problems"),
        ("HS-PS2-4", "Predict gravitational and electrostatic forces between objects")]),
    ("ENVS", "Environmental Science", "Science", [12], "sci", "core", [
        ("HS-ESS2-2", "Show how changes to Earth's surface create feedbacks to other Earth systems"),
        ("HS-ESS3-1", "Explain how natural resources, hazards and climate shape human activity"),
        ("HS-ESS3-4", "Evaluate a solution that reduces human impact on natural systems"),
        ("HS-LS2-7", "Design a solution that reduces the impact of human activity on biodiversity"),
        ("HS-ETS1-3", "Evaluate a solution to a complex problem based on criteria and trade-offs"),
        ("HS-ESS2-4", "Model how variations in energy flow change climate")]),
    ("WHIST", "World History", "Social Studies", [9], "ss", "core", [
        ("6.2.12.HistoryCC.1.a", "Analyze how political and economic factors led to global exploration"),
        ("6.2.12.HistoryCC.2.a", "Compare the causes and effects of revolutions in different regions"),
        ("6.2.12.HistoryUP.3.a", "Assess the impact of industrialization on societies"),
        ("6.2.12.GeoHE.3.a", "Explain how geography influenced patterns of settlement and trade"),
        ("6.2.12.CivicsPI.4.a", "Compare forms of government that emerged in the twentieth century"),
        ("6.2.12.EconGE.5.a", "Analyze the effects of global trade networks on economies")]),
    ("USH1", "U.S. History I", "Social Studies", [10], "ss", "core", [
        ("6.1.12.CivicsPI.2.a", "Explain how the Constitution established a framework for government"),
        ("6.1.12.HistoryCC.3.a", "Analyze the causes and outcomes of westward expansion"),
        ("6.1.12.EconET.3.a", "Explain how economic forces shaped regional development"),
        ("6.1.12.HistoryUP.4.a", "Evaluate differing perspectives on the causes of the Civil War"),
        ("6.1.12.CivicsDP.5.a", "Assess the effectiveness of Reconstruction policies"),
        ("6.1.12.GeoPP.2.a", "Explain how geography shaped colonial and early national life")]),
    ("USH2", "U.S. History II", "Social Studies", [11], "ss", "core", [
        ("6.1.12.HistoryCC.8.a", "Analyze the causes and effects of the Great Depression"),
        ("6.1.12.CivicsHR.13.a", "Evaluate the effectiveness of the civil rights movement"),
        ("6.1.12.EconNE.9.a", "Explain how government policies responded to economic crises"),
        ("6.1.12.HistoryUP.11.a", "Evaluate the decision to enter World War II"),
        ("6.1.12.GeoGI.12.a", "Analyze the impact of Cold War policies around the world"),
        ("6.1.12.HistoryCC.14.a", "Analyze the role of technology in shaping modern society")]),
    ("CIV", "Civics and Economics", "Social Studies", [12], "ss", "core", [
        ("6.3.12.CivicsPD.1", "Develop a plan for public accountability of elected officials"),
        ("6.3.12.CivicsDP.1", "Participate in a simulated deliberation on a public issue"),
        ("6.3.12.EconET.1", "Use economic reasoning to evaluate costs and benefits of a policy"),
        ("6.3.12.HistoryCA.1", "Analyze the role of courts in protecting individual rights"),
        ("9.1.12.PB.1", "Explain how budgeting supports personal financial goals"),
        ("6.3.12.GeoGI.1", "Analyze a global issue from multiple perspectives")]),
    ("SPA1", "Spanish 1", "World Languages", [9], None, "core", [
        ("7.1.NM.IPRET.1", "Identify familiar words and phrases in short spoken and written texts"),
        ("7.1.NM.IPERS.2", "Ask and answer simple questions about familiar topics"),
        ("7.1.NM.PRSNT.1", "Present information about self and family using memorized language"),
        ("7.1.NM.IPRET.4", "Identify cultural practices from authentic materials")]),
    ("SPA2", "Spanish 2", "World Languages", [10], None, "core", [
        ("7.1.NH.IPRET.1", "Understand the main idea of short texts on familiar topics"),
        ("7.1.NH.IPERS.3", "Exchange information on familiar topics in conversation"),
        ("7.1.NH.PRSNT.2", "Describe people, places and events in simple sentences"),
        ("7.1.NH.IPRET.5", "Compare cultural products and practices")]),
    ("SPA3", "Spanish 3", "World Languages", [11], None, "core", [
        ("7.1.IL.IPRET.1", "Understand the main idea and details of texts on a range of topics"),
        ("7.1.IL.IPERS.2", "Sustain conversations on familiar and some unfamiliar topics"),
        ("7.1.IL.PRSNT.3", "Present on academic and cultural topics in connected sentences"),
        ("7.1.IL.IPRET.4", "Analyze cultural perspectives in authentic texts")]),
    ("SPA4", "Spanish 4", "World Languages", [12], None, "core", [
        ("7.1.IH.IPRET.1", "Interpret main ideas and details in a variety of authentic texts"),
        ("7.1.IH.IPERS.2", "Engage in extended conversations on a variety of topics"),
        ("7.1.IH.PRSNT.2", "Present in paragraph-length discourse on academic topics"),
        ("7.1.IH.IPRET.5", "Evaluate cultural perspectives across communities")]),
    ("HLTH9", "Health 9", "Physical Education / Health", [9], "hpe", "core", [
        ("2.1.12.PGD.1", "Develop a health care plan to help prevent and treat diseases"),
        ("2.1.12.EH.1", "Analyze factors that affect emotional and mental health"),
        ("2.3.12.HCDM.1", "Analyze the impact of decisions on personal health and safety"),
        ("2.2.12.LF.1", "Design a personal fitness plan that supports lifelong health")]),
    ("ENGD", "Engineering Design", "Technology / Engineering", [10, 11, 12], "cs", "elective", [
        ("HS-ETS1-1", "Analyze a major global challenge to specify criteria and constraints for a solution"),
        ("HS-ETS1-2", "Design a solution to a complex problem by breaking it into smaller problems"),
        ("8.2.12.ED.1", "Use research to design and create a product that addresses a real-world problem"),
        ("8.2.12.ED.2", "Create a technical drawing of a product using appropriate tools"),
        ("9.4.12.CI.1", "Demonstrate the ability to reflect, analyze and use creative skills and ideas")]),
    ("BUS", "Introduction to Business", "Business Education", [10, 11, 12], "clks", "elective", [
        ("9.2.12.CAP.1", "Analyze unemployment rates for workers with different levels of education"),
        ("9.2.12.CAP.3", "Investigate how continuing education contributes to one's career"),
        ("9.1.12.PB.1", "Explain how budgeting supports personal financial goals"),
        ("9.4.12.CI.1", "Demonstrate the ability to reflect, analyze and use creative skills and ideas"),
        ("9.4.12.CT.2", "Explain the potential benefits of collaborating to solve a problem")]),
    ("ART", "Studio Art", "Visual Arts", [10, 11, 12], None, "elective", []),
    ("BAND", "Concert Band", "Music", [10, 11, 12], None, "elective", []),
]
# Stored codes are upper case, as the pipeline stores them; the catalog keeps its own spelling (catalog_code).
CATALOG_SPELLING = {c.upper(): c for course in COURSES for c, _ in course[6]}
COURSES = [course[:6] + ([(c.upper(), d) for c, d in course[6]],) for course in COURSES]
ELECTIVE_WEIGHTS = {"ENGD": 3, "BUS": 3, "ART": 2, "BAND": 2}
# catalog standing (not_covered for World Languages: the catalog holds no framework for that subject)
DEPRECATED = {"A.REI.3": "math_old"}
NOT_IN_CATALOG = {"HS-PS1-9"}
TEACHERS_PER_COURSE = {"core": 2, "elective": 1}



# ------------------------------------------------------------------------------------------------ helpers
def weekday_on_or_after(d: dt.date) -> dt.date:
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d


def clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def copy_val(v) -> str:
    if v is None:
        return r"\N"
    if isinstance(v, bool):
        return "t" if v else "f"
    if isinstance(v, (list, tuple)):
        return "{" + ",".join(str(x) for x in v) + "}"
    if isinstance(v, dict):
        v = json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    s = str(v)
    return s.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")


def emit_copy(out, table: str, cols: list[str], rows) -> None:
    out.write(f"COPY {table} ({', '.join(cols)}) FROM stdin;\n")
    for r in rows:
        out.write("\t".join(copy_val(v) for v in r) + "\n")
    out.write("\\.\n\n")


GRADE_IN_CODE = re.compile(r"^[0-9]+\.[0-9]+\.([0-9]{1,2})\.")


# ------------------------------------------------------------------------------------------------ generator
class World:
    def __init__(self, seed: int, schools: int, per_grade: int, section_size: int, today: dt.date):
        self.rng = random.Random(seed)
        self.n_schools, self.per_grade, self.section_size, self.today = schools, per_grade, section_size, today
        self.schools, self.students, self.staff, self.courses, self.sections, self.enrollments = [], [], [], [], [], []

    # ---------------------------------------------------------------- people and classes
    def build_people(self):
        rng = self.rng
        sid = tid = sec_id = course_id = 0
        self.teacher_profile: dict[int, float] = {}
        self.student_offset: dict[int, float] = {}
        self.student_grade: dict[int, int] = {}
        self.student_school: dict[int, int] = {}
        self.section_meta: dict[int, dict] = {}       # section row id -> course code, teacher, school, assessed
        staff_raw = []                                 # (id, first, last, staff code)
        id_in_year: Counter = Counter()                # student id = graduation year + 4-digit number

        def new_teacher() -> int:
            nonlocal tid
            tid += 1
            staff_raw.append((tid, f"John{tid:04d}", f"Smith{tid:04d}", f"T{tid:04d}"))
            self.teacher_profile[tid] = rng.choices([p for p, _ in PROFILES], [w for _, w in PROFILES])[0]
            return tid

        for s in range(1, self.n_schools + 1):
            code = f"HS{s}"
            self.schools.append((s, f"Synthetic High School {s}", f"gen:{code}"))
            # students
            by_grade: dict[int, list[int]] = defaultdict(list)
            for grade in (9, 10, 11, 12):
                for _ in range(self.per_grade):
                    sid += 1
                    grad_year = int(SY[-4:]) + 12 - grade        # a senior this year graduates in 2027
                    id_in_year[grad_year] += 1
                    self.students.append((sid, f"Jane{sid:04d}", f"Doe{sid:04d}", grade, s,
                                          f"gen:{grad_year}{id_in_year[grad_year]:04d}"))
                    by_grade[grade].append(sid)
                    self.student_grade[sid], self.student_school[sid] = grade, s
                    r, off = rng.random(), rng.gauss(0, 0.04)
                    acc = 0.0
                    for g_off, share in STUDENT_GROUPS:
                        acc += share
                        if r < acc:
                            off = g_off + rng.gauss(0, 0.02)
                            break
                    self.student_offset[sid] = off
            sped = new_teacher()                       # co-teaches one English 9 and one Algebra 1 section
            # electives chosen by grades 10-12
            elective_of: dict[str, list[int]] = defaultdict(list)
            codes = list(ELECTIVE_WEIGHTS)
            for grade in (10, 11, 12):
                for st in by_grade[grade]:
                    elective_of[rng.choices(codes, [ELECTIVE_WEIGHTS[c] for c in codes])[0]].append(st)
            for (ccode, cname, area, grades, _fw, kind, stds) in COURSES:
                course_id += 1
                self.courses.append((course_id, cname, area, f"gen:{code}:{cname.lower()}"))
                roster = [st for g in grades for st in by_grade[g]] if kind == "core" else elective_of[ccode]
                roster = roster[:]
                rng.shuffle(roster)
                n_sec = max(1, math.ceil(len(roster) / self.section_size))
                teachers = [new_teacher() for _ in range(TEACHERS_PER_COURSE[kind])]
                for k in range(n_sec):
                    sec_id += 1
                    teacher = teachers[k % len(teachers)]
                    gsid = f"{code}-{ccode}:{k + 1}"
                    name = f"{cname} ({k + 1})"
                    members = roster[k::n_sec]
                    rows = [(teacher, True)]
                    if k == 0 and ccode in ("ENG9", "ALG1"):
                        rows.append((sped, False))
                    first_row = None
                    for t, primary in rows:
                        row_id = sec_id if primary else None
                        if not primary:
                            sec_id += 1
                            row_id = sec_id
                        first_row = first_row or row_id
                        self.sections.append((row_id, name, course_id, t, f"gen:{gsid}:T{t:04d}"))
                        self.enrollments.extend((st, row_id) for st in members)
                    profile = clip(self.teacher_profile[teacher] + rng.choice(SECTION_STEP), CLASS_MIN, CLASS_MAX)
                    self.section_meta[first_row] = dict(course=ccode, teacher=teacher, school=s, members=members,
                                                        assessed=bool(stds), profile=profile,
                                                        source_id=f"gen:{gsid}:T{teacher:04d}")
        # display last names (the dashboard groups teachers by last name): Name, Name (F.), Name (F.) #id
        by_last = Counter(l.lower() for _, _, l, _ in staff_raw)
        by_last_init = Counter((l.lower(), f[0]) for _, f, l, _ in staff_raw)
        for i, f, l, code in staff_raw:
            disp = l if by_last[l.lower()] == 1 else (
                f"{l} ({f[0]}.)" if by_last_init[(l.lower(), f[0])] == 1 else f"{l} ({f[0]}.) #{code}")
            self.staff.append((i, f, disp, f"gen:{code}"))

    # ---------------------------------------------------------------- standards difficulty
    def build_difficulty(self):
        self.difficulty: dict[str, float] = {}
        for (_c, _n, _a, _g, _fw, _k, stds) in COURSES:
            codes = [c for c, _ in stds if c not in self.difficulty]
            if len(codes) >= 2:
                hard, easy = self.rng.sample(codes, 2)
                self.difficulty[hard], self.difficulty[easy] = HARD, EASY
            for c, _ in stds:
                self.difficulty.setdefault(c, 0.0)

    # ---------------------------------------------------------------- assessments and attempts
    def build_assessments(self):
        rng = self.rng
        course_by_code = {c[0]: c for c in COURSES}
        self.assessments, self.questions, self.attempts = [], [], []
        mc_id, asm_row = 500000, 0
        cs_jitter: dict[tuple[int, str], float] = {}
        plans: dict[tuple[int, str], list[dict]] = {}            # (teacher, course) -> shared assessment plans

        for sec_row, m in self.section_meta.items():
            if not m["assessed"]:
                continue
            ccode, teacher = m["course"], m["teacher"]
            stds = [c for c, _ in course_by_code[ccode][6]]
            key = (teacher, ccode)
            if key not in plans:
                units = [stds[i:i + 2] for i in range(0, len(stds), 2)]
                shift = rng.randint(0, 3)
                plan, k = [], 0
                d = FIRST_ASSESSMENT + dt.timedelta(days=shift)
                while weekday_on_or_after(d) <= self.today:
                    mc_id += 1
                    unit = k % len(units)
                    taught = [c for u in units[:unit] for c in u]
                    qs = []
                    for _ in range(rng.randint(8, 12)):
                        code = rng.choice(taught) if taught and rng.random() < 0.2 else rng.choice(units[unit])
                        qs.append((code, rng.choice("ABCD"), 1))
                    qs.append((units[unit][0], "Full credit", 2))  # one point-scored question
                    kind = "Test" if k % 3 == 2 else "Quiz"
                    plan.append(dict(mc=mc_id, date=weekday_on_or_after(d), questions=qs,
                                     name=f"{course_by_code[ccode][1]} {kind} {k + 1} (Unit {unit + 1})"))
                    k += 1
                    d += dt.timedelta(days=ASSESSMENT_EVERY_DAYS)
                plans[key] = plan
            for p in plans[key]:
                asm_row += 1
                std_count = Counter(c for c, _, _ in p["questions"])
                self.assessments.append(dict(id=asm_row, name=p["name"], date=p["date"], section=sec_row,
                                             max_score=sum(pp for _, _, pp in p["questions"]), std_count=std_count,
                                             source_id=f"mc:{p['mc']}:{m['source_id']}"))
                for i, (code, ans_key, _pp) in enumerate(p["questions"], start=1):
                    self.questions.append((asm_row, i, f"Question {i}", code, None, None, None, None, ans_key))
                tilt = SCHOOL_TILT[(m["school"] - 1) % len(SCHOOL_TILT)]
                for st in m["members"]:
                    if rng.random() < 0.03:                                   # absent, never made up
                        continue
                    d = p["date"]
                    if rng.random() < 0.08:                                   # make-up a few days later
                        d2 = weekday_on_or_after(d + dt.timedelta(days=rng.randint(1, 3)))
                        d = d2 if d2 <= self.today else d
                    growth = GROWTH_START + (GROWTH_END - GROWTH_START) * min(1.0, (d - SCHOOL_YEAR_START).days / GROWTH_DAYS)
                    responses, cells, score = {}, [], 0
                    for i, (code, ans_key, pp) in enumerate(p["questions"], start=1):
                        jit = cs_jitter.setdefault((sec_row, code), rng.choice([-0.03, 0, 0.03]))
                        target = clip(m["profile"] + self.difficulty[code] + jit + growth + tilt, CLASS_MIN, CLASS_MAX)
                        prob = clip(target + self.student_offset[st], 0.25, 0.995)
                        if pp == 1:
                            g = (1 - prob) / 0.75                             # share of guesses: E[correct] = prob
                            if rng.random() >= g:
                                ans = ans_key
                            elif rng.random() < 0.04:
                                ans = None
                            else:
                                ans = rng.choice("ABCD")
                            pts = 1 if ans == ans_key else 0
                            responses[str(i)] = ans_key if pts else (ans or "No response")
                        else:
                            pts = sum(rng.random() < prob for _ in range(pp))
                            responses[str(i)] = ("Full credit" if pts == pp else
                                                 "Partial (partial credit)" if pts else "No response")
                        score += pts
                        cells.append((code, pts, pp))
                    self.attempts.append(dict(asm=asm_row, student=st, section=sec_row, date=d, score=score,
                                              responses=responses, cells=cells, area=None))

    # ---------------------------------------------------------------- snapshots, standards, mastery
    def build_facts(self):
        course_area = {c[0]: c[2] for c in self.courses}
        sec_course = {s[0]: s[2] for s in self.sections}
        self.snapshots = [(i, f"{SY_SHORT} {mp}", end, SY)
                          for i, (mp, end) in enumerate([x for x in MARKING_PERIODS if x[1] < self.today], start=1)]
        self.snapshots.append((len(self.snapshots) + 1, "Current", self.today, SY))

        area_cells: dict[str, Counter] = defaultdict(Counter)
        grades: dict[str, Counter] = defaultdict(Counter)
        for a in self.attempts:
            area = course_area[sec_course[a["section"]]]
            for code, _pts, _pp in a["cells"]:
                area_cells[code][area] += 1
                grades[code][self.student_grade[a["student"]]] += 1
        descriptions = {c: d for course in COURSES for c, d in course[6]}
        fw_of = {c: course[4] for course in COURSES for c, _ in course[6]}
        self.standards, self.std_id = [], {}
        for i, code in enumerate(sorted(area_cells), start=1):
            self.std_id[code] = i
            subject = sorted(area_cells[code].items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            m = GRADE_IN_CODE.match(code)
            grade = int(m.group(1)) if m else grades[code].most_common(1)[0][0]
            if code in DEPRECATED:
                status, cat_code, fw = "deprecated", code, FW[DEPRECATED[code]]
            elif code in NOT_IN_CATALOG:
                status, cat_code, fw = "not_in_catalog", None, None
            elif fw_of[code] is None:
                status, cat_code, fw = "not_covered", None, None
            else:
                status, fw = "current", FW[fw_of[code]]
                cat_code = re.sub(r"\.([A-Z])$", lambda x: x.group(1).lower(), CATALOG_SPELLING[code])
            self.standards.append((i, code, subject, grade, descriptions[code], status, cat_code, fw))
        self.standard_areas = [(self.std_id[c], area, n) for c in sorted(area_cells) for area, n in sorted(area_cells[c].items())]

        self.results, self.mastery = [], []
        for run_id, _desc, snap_date, _sy in self.snapshots:
            acc: dict[tuple, list[int]] = defaultdict(lambda: [0, 0])
            for a in self.attempts:
                if a["date"] > snap_date:
                    continue
                self.results.append((a["asm"], run_id, a["student"], a["score"], a["responses"]))
                for code, pts, pp in a["cells"]:
                    v = acc[(self.std_id[code], a["student"], a["section"])]
                    v[0] += pts
                    v[1] += pp
            for (std, stu, sec), (pts, pp) in sorted(acc.items()):
                if pp > 0:
                    self.mastery.append((std, run_id, stu, f"{clip(round(pts / pp, 5), 0, 1):.5f}", sec))

    # ---------------------------------------------------------------- output
    def write(self, out):
        today_ts = lambda h, mnt: f"{self.today.isoformat()} {h:02d}:{mnt:02d}:00-05"
        out.write("-- Synthetic nv-live data (generator/generate.py). Every person, id and score is invented.\n"
                  "\\set ON_ERROR_STOP on\nBEGIN;\n"
                  "DO $$ BEGIN\n"
                  "  IF EXISTS (SELECT 1 FROM canvas_sync.students WHERE first_name !~ '^Jane[0-9]{4}$' OR last_name !~ '^Doe[0-9]{4}$')\n"
                  "     OR EXISTS (SELECT 1 FROM canvas_sync.staff WHERE first_name !~ '^John[0-9]{4}$' OR last_name !~ '^Smith[0-9]{4}') THEN\n"
                  "    RAISE EXCEPTION 'refusing to replace data: this database holds non-synthetic people';\n"
                  "  END IF;\nEND $$;\n"
                  "TRUNCATE canvas_sync.schools, canvas_sync.students, canvas_sync.staff, canvas_sync.courses,\n"
                  "         canvas_sync.sections, canvas_sync.enrollments, canvas_sync.data_freshness,\n"
                  "         canvas_sync.pipeline_status, mastery.snapshots, mastery.standards, mastery.standard_areas,\n"
                  "         mastery.standard_mastery, mastery.assessments, mastery.assessment_questions,\n"
                  "         mastery.student_results RESTART IDENTITY;\n")
        out.write("INSERT INTO canvas_sync.subject_areas (key, label) VALUES "
                  + ", ".join(f"('{a}', '{a}')" for a in AREAS) + " ON CONFLICT (key) DO NOTHING;\n\n")
        emit_copy(out, "canvas_sync.schools", ["id", "name", "source_id"], self.schools)
        emit_copy(out, "canvas_sync.students", ["id", "first_name", "last_name", "grade_level", "school_id", "source_id"],
                  self.students)
        emit_copy(out, "canvas_sync.staff", ["id", "first_name", "last_name", "source_id"], self.staff)
        emit_copy(out, "canvas_sync.courses", ["id", "name", "subject", "source_id"], self.courses)
        emit_copy(out, "canvas_sync.sections", ["id", "name", "course_id", "teacher_id", "source_id"], self.sections)
        emit_copy(out, "canvas_sync.enrollments", ["student_id", "section_id"], sorted(set(self.enrollments)))
        emit_copy(out, "mastery.snapshots", ["id", "description", "snapshot_date", "school_year"], self.snapshots)
        emit_copy(out, "mastery.standards", ["id", "code", "subject", "grade_level", "description", "catalog_status",
                                             "catalog_code", "catalog_framework"], self.standards)
        emit_copy(out, "mastery.standard_areas", ["standard_id", "subject", "question_count"], self.standard_areas)
        emit_copy(out, "mastery.assessments", ["id", "name", "type", "assessment_date", "max_score", "section_id",
                                               "standard_ids", "source_id"],
                  ((a["id"], a["name"], "MasteryConnect", a["date"], a["max_score"], a["section"],
                    [self.std_id[c] for c, _ in sorted(a["std_count"].items(), key=lambda kv: (-kv[1], self.std_id[kv[0]]))],
                    a["source_id"]) for a in self.assessments))
        emit_copy(out, "mastery.assessment_questions", ["assessment_id", "question_index", "question_text", "standard_code",
                                                        "answer_a_text", "answer_b_text", "answer_c_text", "answer_d_text",
                                                        "correct_answer"], self.questions)
        emit_copy(out, "mastery.student_results", ["assessment_id", "run_id", "student_id", "score", "responses"],
                  self.results)
        emit_copy(out, "mastery.standard_mastery", ["standard_id", "run_id", "student_id", "mastery_score", "section_id"],
                  self.mastery)
        newest = max((a["date"] for a in self.attempts), default=None)
        emit_copy(out, "canvas_sync.data_freshness", ["source", "label", "loaded_at", "newest_record", "sort_order"], [
            ("genesis", "Genesis", today_ts(0, 12), None, 10),
            ("masteryconnect", "MasteryConnect", today_ts(1, 34), newest, 20),
            ("transform", "Dashboard rebuilt", today_ts(5, 8), None, 90)])
        n_att, n_people = len(self.attempts), len(self.students) + len(self.staff)
        emit_copy(out, "canvas_sync.pipeline_status", ["step", "label", "sort_order", "last_state", "last_attempt_at",
                                                       "last_ok_at", "row_count", "previous_row_count", "note"], [
            ("masteryconnect", "MasteryConnect", 10, "ok", today_ts(1, 30), today_ts(1, 34), n_att, n_att - 412, None),
            ("genesis", "Genesis", 20, "ok", today_ts(0, 0), today_ts(0, 12), n_people + len(self.enrollments),
             n_people + len(self.enrollments), None),
            ("teachers", "Genesis teachers", 30, "ok", today_ts(2, 0), today_ts(2, 1), len(self.staff), len(self.staff), None),
            ("subject_areas", "Department areas", 60, "ok", today_ts(4, 55), today_ts(4, 55), len(AREAS) + 1, len(AREAS) + 1, None),
            ("transform", "Dashboard rebuild", 90, "ok", today_ts(5, 0), today_ts(5, 8), len(self.mastery),
             len(self.mastery) - 380, None)])
        out.write("DO $$ BEGIN\n")
        for t in ("canvas_sync.schools", "canvas_sync.students", "canvas_sync.staff", "canvas_sync.courses",
                  "canvas_sync.sections", "mastery.snapshots", "mastery.standards", "mastery.standard_mastery",
                  "mastery.assessments", "mastery.student_results"):
            out.write(f"  PERFORM setval(pg_get_serial_sequence('{t}', 'id'), coalesce((SELECT max(id) FROM {t}), 1));\n")
        out.write("END $$;\nCOMMIT;\nANALYZE;\n")

    def summary(self) -> str:
        cur = self.snapshots[-1][0]
        lines = [f"schools {len(self.schools)}, students {len(self.students)}, staff {len(self.staff)}, "
                 f"section rows {len(self.sections)}, assessments {len(self.assessments)}, attempts {len(self.attempts)}",
                 f"student_results {len(self.results)}, standard_mastery {len(self.mastery)}",
                 "district average mastery by snapshot:"]
        for run_id, desc, _d, _sy in self.snapshots:
            v = [float(m[3]) for m in self.mastery if m[1] == run_id]
            lines.append(f"  {desc:<14} {sum(v) / len(v):.1%}" if v else f"  {desc:<14} (no data)")
        cls: dict[tuple, list[float]] = defaultdict(list)
        for std, run, _stu, score, sec in self.mastery:
            if run == cur:
                cls[(sec, std)].append(float(score))
        buckets = Counter(min(9, int(sum(v) / len(v) * 10)) for v in cls.values())
        lines.append("class x standard averages, Current: " + ", ".join(
            f"{'<60' if b < 6 else f'{b}0s'}: {n}" for b, n in sorted(buckets.items())))
        code_of = {s[0]: s[1] for s in self.standards}
        hard = [code_of[self.std_id[c]] for c, v in self.difficulty.items() if v == HARD and c in self.std_id]
        lines.append(f"hard standards (-10 pts district-wide): {', '.join(sorted(hard))}")
        return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seed", type=int, default=2027)
    ap.add_argument("--schools", type=int, default=2)
    ap.add_argument("--students-per-grade", type=int, default=120, help="per school (grades 9-12)")
    ap.add_argument("--section-size", type=int, default=24)
    ap.add_argument("--today", type=dt.date.fromisoformat, default=dt.date(2027, 2, 12),
                    help="the 'Current' snapshot date; marking periods ended before it get their own snapshot")
    ap.add_argument("-o", "--output", default="-", help="SQL file to write (default: stdout)")
    a = ap.parse_args()
    if not SCHOOL_YEAR_START < a.today <= dt.date(2027, 6, 30):
        ap.error("--today must fall within the 2026-2027 school year (after 2026-09-08)")
    if a.schools * a.students_per_grade * 4 > 9999:
        ap.error("at most 9999 students in all (names and ids are 4-digit numbers)")
    w = World(a.seed, a.schools, a.students_per_grade, a.section_size, a.today)
    w.build_people()
    w.build_difficulty()
    w.build_assessments()
    w.build_facts()
    out = sys.stdout if a.output == "-" else open(a.output, "w", encoding="utf-8")
    try:
        w.write(out)
    finally:
        if out is not sys.stdout:
            out.close()
    print(w.summary(), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
