import { h } from "../dom.js";
import { announce, speak } from "../voice.js";
import { sourceBadge, helplineList } from "../charts.js";

export function renderScan(_state, root) {
  let scanFile = null;
  const preview = h("img", { className: "preview hidden", alt: "Selected image preview" });
  const result = h("div", { className: "output hidden", "aria-live": "polite" });
  const runBtn = h("button", { type: "button", className: "btn", disabled: true }, "Analyze safely");

  runBtn.addEventListener("click", async () => {
    if (!scanFile) return;
    const fd = new FormData();
    fd.append("file", scanFile);
    try {
      const res = await fetch("/api/scan", { method: "POST", body: fd });
      if (!res.ok) throw new Error((await res.json()).detail || "Scan failed");
      const data = await res.json();
      result.classList.remove("hidden");
      result.classList.toggle("crisis", !!data.crisis);
      result.replaceChildren(
        sourceBadge(data.source),
        h("p", {}, h("strong", {}, "Risk: "), data.risk_level),
        h("p", {}, data.summary),
        h("ul", {}, ...(data.guidance || []).map((g) => h("li", {}, g))),
        h("p", {}, h("em", {}, data.disclaimer)),
        helplineList(data.helplines),
      );
      announce(`Scan complete. Risk ${data.risk_level}.`);
      speak(data.summary);
    } catch (err) {
      announce(err.message || String(err));
    }
  });

  root.append(
    h(
      "section",
      { className: "card", "aria-labelledby": "scan-title" },
      h("h2", { id: "scan-title" }, "Safety Scan"),
      h("p", { className: "lead" }, "Photograph a pill, medication label, or triggering message."),
      h("label", { htmlFor: "scan-file" }, "Choose or capture image"),
      h("input", {
        id: "scan-file",
        className: "file-input",
        type: "file",
        accept: "image/*",
        capture: "environment",
        onChange: (ev) => {
          const file = ev.target.files?.[0];
          scanFile = file || null;
          runBtn.disabled = !file;
          if (file) {
            preview.src = URL.createObjectURL(file);
            preview.classList.remove("hidden");
          } else preview.classList.add("hidden");
        },
      }),
      preview,
      h("div", { className: "toolbar" }, runBtn),
      result,
    ),
  );
}
