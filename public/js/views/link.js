import { h } from "../dom.js";
import { api } from "../api.js";
import { getState, saveProfile, setViewRole } from "../store.js";
import { announce, speak, toast } from "../voice.js";
import { go } from "../router.js";
import { errorPanel, requireProfile } from "./shared.js";

export async function renderLink(state, root) {
  const statusBox = h("div", { id: "link-status" });
  const codeInput = h("input", {
    type: "text",
    id: "claim-code",
    className: "text-input",
    maxlength: "12",
    placeholder: "Enter 6-char code",
    "aria-label": "Pairing code",
    autocomplete: "off",
  });

  root.append(
    h(
      "section",
      { className: "card", "aria-labelledby": "link-title" },
      h("h2", { id: "link-title" }, "Link recovery ↔ caregiver"),
      h(
        "p",
        { className: "lead" },
        "Recovery generates a code. Caregiver claims it. Alerts then flow both ways in-app.",
      ),
      statusBox,
      h(
        "div",
        { className: "toolbar" },
        h(
          "button",
          {
            type: "button",
            className: "btn",
            onClick: async () => {
              if (!requireProfile()) return;
              try {
                const link = await api("/api/link/code", {
                  method: "POST",
                  body: JSON.stringify({ profile_id: getState().profile.id }),
                });
                announce(`Pair code ${link.code}`);
                toast(`Code: ${link.code}`);
                go("link");
              } catch (err) {
                announce(err.message);
              }
            },
          },
          "Generate pair code (recovery)",
        ),
      ),
      h("h3", {}, "Claim as caregiver"),
      h("div", { className: "toolbar" }, codeInput),
      h(
        "button",
        {
          type: "button",
          className: "btn secondary",
          onClick: async () => {
            if (!requireProfile()) return;
            const code = document.getElementById("claim-code")?.value || "";
            try {
              // Ensure caregiver mode profile exists for claim
              let cg = getState().profile;
              if (cg.mode !== "caregiver") {
                cg = await api("/api/profile", {
                  method: "POST",
                  body: JSON.stringify({
                    substance: cg.substance || "alcohol",
                    days_sober: 0,
                    support_person: `Caregiver for ${cg.support_person || "user"}`,
                    mode: "caregiver",
                  }),
                });
                saveProfile(cg);
              }
              const link = await api("/api/link/claim", {
                method: "POST",
                body: JSON.stringify({ code, caregiver_profile_id: cg.id }),
              });
              setViewRole("caregiver");
              announce("Linked successfully.");
              toast(`Linked to ${link.recovery_profile_id.slice(0, 8)}…`);
              go("dashboard");
            } catch (err) {
              announce(err.message);
            }
          },
        },
        "Claim code",
      ),
    ),
  );

  if (!state.profile) {
    statusBox.append(h("p", { className: "empty" }, "Create a profile first."));
    return;
  }
  try {
    const link = await api(`/api/link/status/${state.profile.id}`);
    if (!link) {
      statusBox.append(h("p", { className: "empty" }, "No active link."));
      return;
    }
    statusBox.append(
      h(
        "div",
        { className: "output" },
        h("p", { className: "field-label" }, "Your pairing code"),
        h("p", {}, h("span", { className: "pair-code" }, link.code)),
        h(
          "p",
          { className: link.caregiver_profile_id ? "" : "muted" },
          link.caregiver_profile_id
            ? "Caregiver connected — alerts are flowing."
            : "Waiting for a caregiver to claim this code.",
        ),
        h(
          "div",
          { className: "toolbar" },
          h(
            "button",
            {
              type: "button",
              className: "btn ghost",
              onClick: () => speak(`Your pairing code is ${link.code.split("").join(", ")}`),
            },
            "Read code aloud",
          ),
          navigator.clipboard
            ? h(
                "button",
                {
                  type: "button",
                  className: "btn ghost",
                  onClick: async () => {
                    await navigator.clipboard.writeText(link.code);
                    toast("Code copied");
                  },
                },
                "Copy code",
              )
            : null,
        ),
      ),
    );
  } catch (err) {
    statusBox.append(errorPanel(err, () => go("link")));
  }
}
