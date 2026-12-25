const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const n = Object.assign(document.createElement(tag), props);
  n.append(...kids);
  return n;
};
const canRewrite = document.body.dataset.rewrite === "yes";
let picked = null;

const EXAMPLE_JOB = `Software Engineer Intern, Backend

What you will do
• Build and maintain REST APIs in Python or Node.js
• Design PostgreSQL tables and write efficient queries
• Write unit tests and review code with the team
• Deploy services with Docker and GitHub Actions

What we look for
• Final-year student or recent graduate in computer science or a related field
• Good understanding of data structures and algorithms
• Clear written communication

Nice to have
• Experience with Kubernetes or Terraform
• Familiarity with Redis or Kafka`;
const EXAMPLE_CV = `Asha Rao
asha.rao@example.com | +91 90000 00000 | github.com/example

Education
B.E. in Computer Engineering, expected 2027

Experience
Paper Boat Labs | Software Intern Jan 2026 - Jun 2026
• Built 12 REST endpoints in Node.js and Express for a stationery shop's order system
• Moved order data from spreadsheets to PostgreSQL and cut report time from 2 hours to 5 minutes
• Responsible for fixing bugs reported by the support team

Projects
Bus Tracker
• Developed a React app that shows live positions of 30 city buses on a map
• Packed the app in Docker and set up GitHub Actions to test every change
Study Planner
• Worked on a planner that sorts subjects by exam date

Skills
JavaScript, Python, React, Node.js, Express, PostgreSQL, Docker, GitHub Actions, Git, Linux`;

function choose(file) {
  picked = file;
  $("filename").replaceChildren(file ? el("strong", { textContent: file.name }) : "Choose a file");
  $("status").textContent = "";
}
$("file").onchange = (e) => choose(e.target.files[0] ?? null);
for (const name of ["dragover", "dragleave", "drop"])
  $("drop").addEventListener(name, (e) => {
    e.preventDefault();
    $("drop").classList.toggle("over", name === "dragover");
    if (name === "drop" && e.dataTransfer.files[0]) choose(e.dataTransfer.files[0]);
  });

function problem(text) {
  $("status").textContent = text;
  $("status").className = "bad";
}

async function send() {
  if (!picked) return problem("Choose your resume first.");
  const body = new FormData();
  body.set("resume", picked);
  body.set("job", $("job").value);
  $("status").className = "";
  $("status").textContent = "Reading your resume…";
  const buttons = [...$("form").querySelectorAll("button")];
  buttons.forEach((b) => (b.disabled = true));
  try {
    const res = await fetch("/api/check", { method: "POST", body });
    const data = await res.json().catch(() => null);
    if (!res.ok || !data) throw new Error(data?.error ?? (res.status === 413 ? "This file is over 4 MB. Export a smaller PDF and try again." : "The check did not finish. Please try again in a minute."));
    $("status").textContent = "";
    show(data);
  } catch (e) {
    problem(e instanceof TypeError ? "No internet connection. Check it and try again." : e.message);
  } finally {
    buttons.forEach((b) => (b.disabled = false));
  }
}
$("form").onsubmit = (e) => (e.preventDefault(), send());
$("example").onclick = () => {
  choose(new File([EXAMPLE_CV], "asha-rao-example.txt", { type: "text/plain" }));
  $("job").value = EXAMPLE_JOB;
  send();
};
$("again").onclick = () => {
  $("result").hidden = true;
  $("start").hidden = false;
  scrollTo(0, 0);
  $("file").focus();
};

const list = (names) => (names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`);

function explain(part) {
  const box = $("why");
  const title = { yes: "Your resume shows this", partly: "Partly shown", no: "Not found in your resume" }[part.state];
  box.className = part.state;
  box.replaceChildren(el("h2", { textContent: title }));
  if (part.proof) box.append(el("p", { textContent: "Closest line in your resume:" }), el("blockquote", { textContent: part.proof }));
  if (part.missing.length) box.append(el("p", { textContent: `${list(part.missing)} ${part.missing.length > 1 ? "are" : "is"} not in your resume. If you have used ${part.missing.length > 1 ? "them" : "it"}, add a point that shows where.` }));
  else if (part.state !== "yes") box.append(el("p", { textContent: "If you have done this, write one point about it in your own words." }));
  if (part.nice) box.append(el("p", { textContent: "This one is nice to have, so it counts less." }));
}

/** On a phone the explanation opens right under the marked line. On a wide screen it stays at the side. */
function place(mark) {
  if (matchMedia("(max-width: 860px)").matches) mark.after($("why"));
  else document.querySelector("aside").prepend($("why"));
}

function show(r) {
  document.querySelector("aside").prepend($("why"));
  $("start").hidden = true;
  $("result").hidden = false;
  $("score").querySelector("strong").textContent = r.score;
  const job = r.job;
  $("jobpart").hidden = !job;
  if (job) {
    const asks = job.parts.filter((p) => p.state);
    const yes = asks.filter((p) => p.state === "yes").length;
    const gaps = job.skills.filter((s) => !s.have && s.must).map((s) => s.name);
    $("verdict").textContent = asks.length ? `Your resume proves ${yes} of ${asks.length} requirements` : "No clear requirements found";
    $("detail").textContent = !asks.length ? "Paste the part of the post that lists the skills and duties."
      : gaps.length ? `Biggest gaps: ${list(gaps.slice(0, 4))}.` : "Every must-have skill in the post is somewhere in your resume.";
    if (job.years >= 2) $("detail").textContent += ` The post asks for ${job.years}+ years of experience.`;
    const box = $("marked");
    box.replaceChildren(
      ...job.parts.map((p) => {
        if (!p.state) return document.createTextNode(p.text);
        const [, lead, main, tail] = p.text.match(/^([\s•*\-–·]*)([\s\S]*?)(\s*)$/);
        // A span, because a real button can't wrap across lines like marked text does.
        const b = el("span", { className: `ask ${p.state}`, textContent: main, tabIndex: 0 });
        b.setAttribute("role", "button");
        b.append(el("span", { className: "sr", textContent: { yes: " (shown)", partly: " (partly shown)", no: " (not found)" }[p.state] }));
        b.onclick = () => {
          box.querySelector("[aria-pressed=true]")?.setAttribute("aria-pressed", "false");
          b.setAttribute("aria-pressed", "true");
          explain(p);
          place(b);
        };
        b.onkeydown = (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), b.click());
        b.setAttribute("aria-pressed", "false");
        p.button = b;
        const f = document.createDocumentFragment();
        f.append(lead, b, tail);
        return f;
      }),
    );
    (asks.find((p) => p.state === "no" && !p.nice) ?? asks[0])?.button.setAttribute("aria-pressed", "true");
    const first = asks.find((p) => p.state === "no" && !p.nice) ?? asks[0];
    if (first) (explain(first), place(first.button));
    else $("why").replaceChildren();
    const group = (title, items) => (items.length ? [el("h3", { textContent: title }), el("p", { textContent: items.join(", ") })] : []);
    $("skills").replaceChildren(
      ...group("Skills you have", job.skills.filter((s) => s.have).map((s) => s.name)),
      ...group("Must-have, missing", gaps),
      ...group("Nice to have, missing", job.skills.filter((s) => !s.have && !s.must).map((s) => s.name)),
    );
  } else {
    const fixes = r.writing.checks.filter((c) => !c.ok).length;
    $("verdict").textContent = fixes ? `${fixes} thing${fixes > 1 ? "s" : ""} to fix in your resume` : "Your resume is in good shape";
    $("detail").textContent = r.skills_found.length ? `Skills found: ${r.skills_found.slice(0, 14).join(", ")}${r.skills_found.length > 14 ? " and more" : ""}.` : "";
  }
  $("writing").querySelector("h2").textContent = `How it is written: ${r.writing.score} out of 100`;
  $("checks").replaceChildren(
    ...r.writing.checks.map((c) =>
      el("li", { className: c.ok ? "ok" : "fix" }, el("h3", { textContent: c.name }), el("p", { textContent: c.note }), ...(c.lines.length ? [el("ul", {}, ...c.lines.map(line))] : [])),
    ),
  );
  scrollTo(0, 0);
  $("verdict").focus({ preventScroll: true });
}

function line(text) {
  const li = el("li", { textContent: text });
  if (!canRewrite || text.length < 12) return li;
  const b = el("button", { type: "button", className: "small", textContent: "Suggest a rewrite", title: "Sends only this line to Google Gemini" });
  b.onclick = async () => {
    b.disabled = true;
    b.textContent = "Writing…";
    try {
      const res = await fetch("/api/rewrite", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: text.slice(0, 500) }) });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error ?? "No suggestion right now.");
      b.replaceWith(el("p", { className: "better", textContent: data.text }));
    } catch (e) {
      b.disabled = false;
      b.textContent = e instanceof TypeError ? "No internet. Try again" : `${e.message} Try again`;
    }
  };
  li.append(el("br"), b);
  return li;
}
