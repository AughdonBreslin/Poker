"""A little localhost site for the solver/cfr/ CFR variants: one page per
implemented method (currently just vanilla CFR on Kuhn poker), each showing
the trained strategy and letting a human play hands against the bot, plus a
home page indexing them. New pages get added here as new solver/cfr/ stages
land (research/scaffold-log.md's build order: cfr_plus.py, then
predictive_cfr_plus.py, then mccfr.py).

Bot decisions are sampled from the average strategy vanilla CFR converges
to, not the per-iteration regret-matched strategy, matching Neller & Lanctot
2013's point that it is the *average* strategy that approaches equilibrium.
"""

import json
import random
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from solver.cfr.vanilla import train
from solver.games.kuhn import ACTIONS, current_player, deal, is_terminal, legal_actions, payoff

TRAINING_ITERATIONS = 200_000
PORT = 8770
STATIC_DIR = Path(__file__).parent / "web" / "static"

ACTION_LABELS = {
    False: {"p": "checked", "b": "bet"},
    True: {"p": "folded", "b": "called"},
}


class KuhnSession:
    def __init__(self, avg_strategy, rng):
        self.avg_strategy = avg_strategy
        self.rng = rng
        self.cards = None
        self.history = None
        self.human_seat = None
        self.running_total = 0
        # Who acts first alternates every hand; which seat starts it off is
        # the only thing left to chance.
        self._next_human_seat = self.rng.choice((0, 1))

    def new_hand(self):
        self.cards = deal(self.rng)
        self.human_seat = self._next_human_seat
        self._next_human_seat = 1 - self._next_human_seat
        self.history = ""
        self._play_bot_turns()
        return self.state()

    def act(self, action):
        if self.history is None or is_terminal(self.history):
            raise ValueError("no hand awaiting an action; call new_hand() first")
        if action not in ACTIONS:
            raise ValueError(f"illegal action {action!r}")

        self.history += action
        self._play_bot_turns()
        return self.state()

    def _bot_action(self):
        bot_seat = 1 - self.human_seat
        info_set = self.cards[bot_seat] + self.history
        strategy = self.avg_strategy.get(info_set, [0.5, 0.5])
        return ACTIONS[0] if self.rng.random() < strategy[0] else ACTIONS[1]

    def _play_bot_turns(self):
        while not is_terminal(self.history) and current_player(self.history) != self.human_seat:
            self.history += self._bot_action()

    def _log(self):
        entries = []
        for i, action in enumerate(self.history):
            actor_seat = i % 2
            facing_bet = i > 0 and self.history[i - 1] == "b"
            actor = "You" if actor_seat == self.human_seat else "Bot"
            entries.append(f"{actor} {ACTION_LABELS[facing_bet][action]}")
        return entries

    def state(self):
        terminal = is_terminal(self.history)
        result = {
            "history": self.history,
            "log": self._log(),
            "humanSeat": self.human_seat,
            "humanCard": self.cards[self.human_seat],
            "terminal": terminal,
            "legalActions": [] if terminal else list(legal_actions(self.history)),
            "facingBet": bool(self.history) and self.history[-1] == "b",
        }
        if terminal:
            pl0_payoff = payoff(self.cards, self.history)
            human_payoff = pl0_payoff if self.human_seat == 0 else -pl0_payoff
            result["botCard"] = self.cards[1 - self.human_seat]
            result["humanPayoff"] = human_payoff
            self.running_total += human_payoff

        result["runningTotal"] = self.running_total
        return result


def render_meter(avg_strategy, info_set):
    p_pass, p_bet = avg_strategy[info_set]
    return (
        '<div class="meter-item">'
        f'<span class="meter-label">{info_set}</span>'
        f'<div class="meter" style="--pct: {p_bet * 100:.1f}" '
        f'title="{info_set}: P(check/fold) = {p_pass:.3f}, P(bet/call) = {p_bet:.3f}">'
        f'<div class="meter-hole">{p_bet:.2f}</div>'
        "</div>"
        "</div>"
    )


def render_meter_grid(avg_strategy, info_sets):
    return '<div class="meter-grid">' + "".join(render_meter(avg_strategy, s) for s in info_sets) + "</div>"


def render_strategy_tiers(avg_strategy):
    # The three decision tiers of Kuhn poker's game tree, by history length:
    # history "" (first to act), history length 1 (second to act, split by
    # what they're facing), history "pb" (the first-to-act player's third
    # action, after being check-raised).
    return f"""
    <div class="tier-row">
      <div class="strategy-tier">
        <div class="tier-title">First to act</div>
        {render_meter_grid(avg_strategy, ["J", "Q", "K"])}
      </div>
      <div class="strategy-tier">
        <div class="tier-title">Second to act</div>
        <div class="tier-subgroup">
          <div class="subgroup-label">Facing a check</div>
          {render_meter_grid(avg_strategy, ["Jp", "Qp", "Kp"])}
        </div>
        <div class="tier-subgroup">
          <div class="subgroup-label">Facing a bet</div>
          {render_meter_grid(avg_strategy, ["Jb", "Qb", "Kb"])}
        </div>
      </div>
      <div class="strategy-tier">
        <div class="tier-title">Third action (after check, bet)</div>
        {render_meter_grid(avg_strategy, ["Jpb", "Qpb", "Kpb"])}
      </div>
    </div>
    """


HOME_PAGE_HTML = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Counter Factual Regret Minimization</title>
<link rel="stylesheet" href="/styles/tokens.css">
<link rel="stylesheet" href="/styles/system.css">
<link rel="stylesheet" href="/styles/components.css">
<link rel="stylesheet" href="/styles/home.css">
</head>
<body class="ui home">
  <div class="container">
    <header class="page-head">
      <div class="eyebrow">// Counter Factual Regret Minimization</div>
      <h1>Counter Factual Regret Minimization</h1>
      <p class="lede">Interactive notes and playable demos for the counterfactual regret
      minimization solver built in <code>research/</code> and <code>solver/</code>: one
      page per algorithm stage, in the order each is implemented and verified.</p>
    </header>
    <main>
      <ul class="project-list">
        <li>
          <a class="project-row" href="/pages/vanilla-cfr-kuhn">
            <span class="pr-n">01</span>
            <span class="pr-main">
              <span class="pr-title">Vanilla CFR: Kuhn Poker</span>
              <span class="pr-desc">Chance-sampled CFR trained on Kuhn poker, verified against Kuhn's -1/18 closed-form equilibrium. Play a hand against the trained bot.</span>
            </span>
            <span class="pr-cat">CFR</span>
          </a>
        </li>
        <li>
          <div class="project-row is-planned">
            <span class="pr-n">02</span>
            <span class="pr-main">
              <span class="pr-title">CFR+</span>
              <span class="pr-desc">Regret-floor + iteration-weighting speedup (Tammelin 2014). Planned next per research/scaffold-log.md.</span>
            </span>
            <span class="pr-cat">Planned</span>
          </div>
        </li>
        <li>
          <div class="project-row is-planned">
            <span class="pr-n">03</span>
            <span class="pr-main">
              <span class="pr-title">Predictive RM+</span>
              <span class="pr-desc">Predictive Blackwell approachability speedup (Farina, Kroer, Sandholm 2020). Planned.</span>
            </span>
            <span class="pr-cat">Planned</span>
          </div>
        </li>
        <li>
          <div class="project-row is-planned">
            <span class="pr-n">04</span>
            <span class="pr-main">
              <span class="pr-title">MCCFR</span>
              <span class="pr-desc">Monte Carlo sampling for CFR (Lanctot et al. 2009). Planned.</span>
            </span>
            <span class="pr-cat">Planned</span>
          </div>
        </li>
      </ul>
    </main>
  </div>
</body>
</html>
"""


CFR_PAGE_TEMPLATE = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Vanilla CFR: Kuhn Poker</title>
<link rel="stylesheet" href="/styles/tokens.css">
<link rel="stylesheet" href="/styles/system.css">
<link rel="stylesheet" href="/styles/components.css">
<link rel="stylesheet" href="/styles/kuhn.css">
</head>
<body class="ui kuhn-page">
  <div class="container">
    <a class="back-link" href="/">&larr; All explainers</a>
    <header class="page-head">
      <div class="eyebrow">// Counter Factual Regret Minimization / 01</div>
      <h1>Vanilla CFR: Kuhn Poker</h1>
      <p class="lede">Chance-sampled counterfactual regret minimization (Algorithm 1 of Neller
      &amp; Lanctot 2013) trained on Kuhn poker, the toy game this project uses to hand-verify
      each solver/cfr/ stage before scaling up.</p>
    </header>

    <h2>Rules</h2>
    <p>Three cards (J &lt; Q &lt; K), two players. Each antes 1 chip and is dealt one card.
    The player to act first may check or bet 1 chip. Two checks or two bets means showdown
    (higher card wins the pot). A bet followed by a fold gives the pot to the bettor. A bet
    followed by a call means showdown for the doubled pot.</p>

    <h2>Trained strategy</h2>
    <p class="caption">{iterations} chance-sampled iterations. Average game value to the
    first-to-act player: <span class="readout"><b>{avg_value:.4f}</b></span>
    (known equilibrium: -1/18 &asymp; -0.0556, see references below).</p>

    <div class="notation-key">
      <span><code>p</code> = pass (check if first to act, fold if facing a bet)</span>
      <span><code>b</code> = bet (bet if first to act, call if facing a bet)</span>
      <span>Info set label = card dealt + history so far</span>
    </div>

    <div class="meter-legend">
      <span class="legend-item"><span class="swatch fill"></span>P(bet / call)</span>
      <span class="legend-item"><span class="swatch track"></span>P(check / fold)</span>
    </div>

    {strategy_tiers}

    <h2>Play a hand</h2>
    <div class="table-felt">
      <div class="cards-row">
        <div class="card-slot">
          <span class="card-slot-label">You</span>
          <div class="card-back" id="human-card"></div>
          <div class="dealer-button" id="human-dealer" style="display: none;">D</div>
        </div>
        <div class="card-slot">
          <span class="card-slot-label">Bot</span>
          <div class="card-back" id="bot-card"></div>
          <div class="dealer-button" id="bot-dealer" style="display: none;">D</div>
        </div>
      </div>
      <div class="play-log" id="log">Click &quot;Deal&quot; to start.</div>
      <div class="play-result" id="result"></div>
      <div class="play-controls">
        <button class="btn-loud btn-deal" id="deal">Deal</button>
        <button class="btn-loud btn-passive" id="act-p" disabled>Check</button>
        <button class="btn-loud btn-aggressive" id="act-b" disabled>Bet</button>
      </div>
      <div class="chip-tally">
        <div class="chip-total" id="chip-total"><span class="chip-total-label">Running total</span>0</div>
      </div>
    </div>

    <h2>References</h2>
    <ul class="refs">
      <li>
        <span class="ref-title">Kuhn, H. W. (1950). Simplified Two-Person Poker.</span>
        <span class="ref-meta">In <em>Contributions to the Theory of Games</em>, Vol. I, pp. 97&ndash;103. Princeton University Press. Origin of the game and the -1/18 equilibrium value; confirmed via <a href="https://gki.informatik.uni-freiburg.de/teaching/ss18/gametheory/gametheory10.pdf">Nebel &amp; Mattm&uuml;ller, Game Theory: Poker (Albert-Ludwigs-Universit&auml;t Freiburg)</a>, since no free full text of the original was located.</span>
      </li>
      <li>
        <span class="ref-title"><a href="https://modelai.gettysburg.edu/2013/cfr/cfr.pdf">Neller, T. W., &amp; Lanctot, M. (2013). An Introduction to Counterfactual Regret Minimization.</a></span>
        <span class="ref-meta">Section 3.4 / Algorithm 1: the CFR training-loop pseudocode this implementation (<code>solver/cfr/vanilla.py</code>) follows line-for-line, applied to the Kuhn poker worked example.</span>
      </li>
    </ul>

    <div class="site-footer">
      <span class="credit">Part of the CFR research project in this repository. See <code>research/scaffold-log.md</code> for the build order.</span>
    </div>
  </div>

<script>
async function postJSON(url, body) {{
  const res = await fetch(url, {{
    method: "POST",
    headers: {{"Content-Type": "application/json"}},
    body: body ? JSON.stringify(body) : undefined,
  }});
  return res.json();
}}

function cardFaceHTML(rank) {{
  return `<span class="corner">${{rank}}</span><span class="pip">${{rank}}</span><span class="corner br">${{rank}}</span>`;
}}

function render(state) {{
  const humanCardEl = document.getElementById("human-card");
  humanCardEl.className = `card-face rank-${{state.humanCard}} card-pop`;
  humanCardEl.innerHTML = cardFaceHTML(state.humanCard);

  const botCardEl = document.getElementById("bot-card");
  if (state.terminal) {{
    botCardEl.className = `card-face rank-${{state.botCard}} card-pop`;
    botCardEl.innerHTML = cardFaceHTML(state.botCard);
  }} else {{
    botCardEl.className = "card-back";
    botCardEl.innerHTML = "";
  }}

  // The dealer button marks whoever is second to act this hand (seat 1;
  // seat 0 always acts first by the game's own rule).
  const humanIsSecondToAct = state.humanSeat === 1;
  document.getElementById("human-dealer").style.display = humanIsSecondToAct ? "flex" : "none";
  document.getElementById("bot-dealer").style.display = humanIsSecondToAct ? "none" : "flex";

  const lines = [...state.log];
  if (state.terminal) {{
    document.getElementById("result").textContent =
      state.humanPayoff >= 0 ? `You win ${{state.humanPayoff}} chip(s)` : `You lose ${{-state.humanPayoff}} chip(s)`;
  }} else {{
    document.getElementById("result").textContent = "";
  }}
  document.getElementById("log").textContent = lines.length ? lines.join("\\n") : "Your move.";

  const checkBtn = document.getElementById("act-p");
  const betBtn = document.getElementById("act-b");
  checkBtn.disabled = betBtn.disabled = state.terminal;
  checkBtn.textContent = state.facingBet ? "Fold" : "Check";
  betBtn.textContent = state.facingBet ? "Call" : "Bet";

  renderChipTally(state.runningTotal);
}}

function renderChipTally(total) {{
  const sign = total > 0 ? "up" : total < 0 ? "down" : "";

  const totalEl = document.getElementById("chip-total");
  totalEl.className = `chip-total ${{sign}}`;
  const label = document.createElement("span");
  label.className = "chip-total-label";
  label.textContent = "Running total";
  totalEl.replaceChildren(label, document.createTextNode(total > 0 ? `+${{total}}` : `${{total}}`));
}}

document.getElementById("deal").addEventListener("click", async () => {{
  render(await postJSON("/api/new-hand"));
}});
document.getElementById("act-p").addEventListener("click", async () => {{
  render(await postJSON("/api/act", {{action: "p"}}));
}});
document.getElementById("act-b").addEventListener("click", async () => {{
  render(await postJSON("/api/act", {{action: "b"}}));
}});
</script>
</body>
</html>
"""


def make_handler(session, pages):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def _send_json(self, payload, status=200):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_bytes(self, body, content_type, status=200):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path in pages:
                self._send_bytes(pages[self.path].encode("utf-8"), "text/html; charset=utf-8")
                return

            if self.path.startswith("/styles/") and "/" not in self.path[len("/styles/"):]:
                css_path = STATIC_DIR / self.path[len("/styles/"):]
                if css_path.is_file() and css_path.parent == STATIC_DIR:
                    self._send_bytes(css_path.read_bytes(), "text/css; charset=utf-8")
                    return

            self.send_response(404)
            self.end_headers()

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""

            try:
                if self.path == "/api/new-hand":
                    self._send_json(session.new_hand())
                elif self.path == "/api/act":
                    action = json.loads(raw)["action"]
                    self._send_json(session.act(action))
                else:
                    self._send_json({"error": "not found"}, status=404)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)

    return Handler


def main():
    print(f"Training vanilla CFR on Kuhn poker ({TRAINING_ITERATIONS} iterations)...")
    avg_value, avg_strategy = train(TRAINING_ITERATIONS, rng=random.Random())

    cfr_page_html = CFR_PAGE_TEMPLATE.format(
        iterations=TRAINING_ITERATIONS,
        avg_value=avg_value,
        strategy_tiers=render_strategy_tiers(avg_strategy),
    )
    pages = {
        "/": HOME_PAGE_HTML,
        "/pages/vanilla-cfr-kuhn": cfr_page_html,
    }
    session = KuhnSession(avg_strategy, random.Random())

    server = ThreadingHTTPServer(("localhost", PORT), make_handler(session, pages))
    print(f"Serving on http://localhost:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
