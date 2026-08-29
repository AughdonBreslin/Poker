"""A little localhost site for the solver/cfr/ CFR variants: one page per
game, with a tab per algorithm as each is implemented and verified against
that game.

The Kuhn poker page shows vanilla CFR, CFR+, and predictive RM+, each tab
with its trained strategy and a hand you can play against that algorithm's
bot. MCCFR was also implemented and verified (solver/cfr/mccfr.py) but is
left off that page: on a tree as small as Kuhn's it touches more nodes per
iteration than the others, not fewer, so it has no advantage to show there
(research/scaffold-log.md, 2026-07-30 entry).

The Leduc hold'em page shows all four, including MCCFR, whose sampling does
pay on a tree that size. It shows every one of Leduc's 288 information sets
at once rather than a selection: too many to label one at a time, few enough
to draw, so position carries the labelling instead. It has its own
play-a-hand mode, with three buttons rather than Kuhn's two and a board card
that turns over between the rounds.

Bot decisions are sampled from the average strategy each algorithm converges
to, not the per-iteration regret-matched strategy, matching Neller & Lanctot
2013's point that it is the *average* strategy that approaches equilibrium.
"""

import json
import math
import random
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Running this file directly puts solver/ on the path rather than the repo
# root, so `import solver` would fail. pytest.ini fixes that for tests; this
# fixes it for `python solver/webapp.py`, which is how the README says to
# start the site.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from solver.cfr.cfr_plus import train as train_cfr_plus
from solver.cfr.exploitability import exploitability, profile_value
from solver.cfr.mccfr import sample_index
from solver.cfr.mccfr import train as train_mccfr
from solver.cfr.predictive_cfr_plus import train as train_predictive
from solver.cfr.vanilla import train as train_vanilla
from solver.games import kuhn, leduc
from solver.games.kuhn import ACTIONS, EQUILIBRIUM_STRATEGY, current_player, deal, is_terminal, legal_actions, payoff

TRAINING_ITERATIONS = 200_000
PORT = 8081
STATIC_DIR = Path(__file__).parent / "web" / "static"

CONVERGENCE_CHECKPOINTS = [10, 30, 100, 300, 1_000, 3_000, 10_000, 30_000]
CONVERGENCE_SEEDS = range(8)

ALGO_LABELS = {"vanilla": "CFR", "cfr_plus": "CFR+", "predictive": "Predictive RM+", "mccfr": "MCCFR"}
ALGO_COLORS = {"vanilla": "#8a6fd8", "cfr_plus": "#2f96b8", "predictive": "#e0567a", "mccfr": "#57b184"}

# Leduc trains at a lower budget than Kuhn: its tree is ten times the size
# per iteration, and the page has to be servable in a reasonable time.
LEDUC_TRAINING_ITERATIONS = 30_000
LEDUC_CHECKPOINTS = [100, 300, 1_000, 3_000, 10_000]
LEDUC_SEEDS = range(2)
LEDUC_ALGORITHMS = ("vanilla", "cfr_plus", "predictive", "mccfr")

# The expected winnings of the first player under any exact Nash equilibrium
# of two-player Leduc, solved by sequence-form linear programming and quoted
# in Lanctot et al. 2017 (research/papers.md). External to this project, so
# it is a real check on the trained numbers rather than a restatement of
# them.
LEDUC_PUBLISHED_VALUE = -0.085606424078

# Kuhn's closed-form equilibrium family expresses every info set's bet/call
# probability in terms of alpha (the first-to-act player's Jack-bluffing
# rate): bet(K) = 3*alpha, and the second-to-act player's four probabilities
# are fixed constants regardless of alpha. Shown under every tab's meters,
# not just the Equilibrium tab's, so a trained strategy's own numbers can be
# checked against the relationship directly: alpha is read off that
# strategy's own J meter, then 3*alpha, 1/3, etc. can be compared by eye
# against what CFR actually converged to.
_ALPHA_RELATIVE_LABELS = {
    "Q": "0",
    "K": "3&alpha;",
    "Jp": "1/3",
    "Qp": "0",
    "Kp": "1",
    "Jb": "0",
    "Qb": "1/3",
    "Kb": "1",
    "Jpb": "0",
    "Qpb": "&alpha; + 1/3",
    "Kpb": "1",
}


def alpha_labels_for(avg_strategy):
    labels = dict(_ALPHA_RELATIVE_LABELS)
    labels["J"] = f"&alpha; = {avg_strategy['J'][1]:.3f}"
    return labels

ACTION_LABELS = {
    False: {"p": "checked", "b": "bet"},
    True: {"p": "folded", "b": "called"},
}


class GameSession:
    """Playing hands against a trained bot, for any game in solver/games/.

    Everything here is the protocol: deal a hand, let the bot act until it is
    the human's turn, apply the human's action, score it. What each game adds
    on top is wording for the log and whatever the page needs to draw a
    table, which is what the two subclasses below supply.
    """

    game = None

    def __init__(self, algorithms, rng):
        self.algorithms = algorithms
        self.algorithm = next(iter(algorithms))
        self.rng = rng
        self.cards = None
        self.history = None
        self.human_seat = None
        self.running_totals = {algorithm: 0 for algorithm in algorithms}
        # Who acts first alternates every hand; which seat starts it off is
        # the only thing left to chance.
        self._next_human_seat = self.rng.choice((0, 1))

    def set_algorithm(self, algorithm):
        if algorithm not in self.algorithms:
            raise ValueError(f"unknown algorithm {algorithm!r}")
        self.algorithm = algorithm
        self.history = None

    def new_hand(self):
        self.cards = self.game.deal(self.rng)
        self.human_seat = self._next_human_seat
        self._next_human_seat = 1 - self._next_human_seat
        self.history = ""
        self._play_bot_turns()
        return self.state()

    def act(self, action):
        if self.history is None or self.game.is_terminal(self.history):
            raise ValueError("no hand awaiting an action; call new_hand() first")
        if action not in self.game.legal_actions(self.history):
            raise ValueError(f"illegal action {action!r}")

        self.history += action
        self._play_bot_turns()
        return self.state()

    def _bot_action(self):
        actions = self.game.legal_actions(self.history)
        info_set = self.game.info_set(self.cards, self.history)
        strategy = self.algorithms[self.algorithm].get(info_set, [1.0 / len(actions)] * len(actions))
        return actions[sample_index(strategy, self.rng)]

    def _play_bot_turns(self):
        while (
            not self.game.is_terminal(self.history)
            and self.game.current_player(self.history) != self.human_seat
        ):
            self.history += self._bot_action()

    def _log(self):
        raise NotImplementedError

    def _extra_state(self, terminal):
        return {}

    def state(self):
        terminal = self.game.is_terminal(self.history)
        result = {
            "history": self.history,
            "log": self._log(),
            "algorithm": self.algorithm,
            "humanSeat": self.human_seat,
            "humanCard": self.cards[self.human_seat],
            "terminal": terminal,
            "legalActions": [] if terminal else list(self.game.legal_actions(self.history)),
        }
        if terminal:
            pl0_payoff = self.game.payoff(self.cards, self.history)
            human_payoff = pl0_payoff if self.human_seat == 0 else -pl0_payoff
            result["botCard"] = self.cards[1 - self.human_seat]
            result["humanPayoff"] = human_payoff
            self.running_totals[self.algorithm] += human_payoff

        result.update(self._extra_state(terminal))
        result["runningTotal"] = self.running_totals[self.algorithm]
        return result


class KuhnSession(GameSession):
    game = kuhn

    def _log(self):
        entries = []
        for i, action in enumerate(self.history):
            actor_seat = i % 2
            facing_bet = i > 0 and self.history[i - 1] == "b"
            actor = "You" if actor_seat == self.human_seat else "Bot"
            entries.append(f"{actor} {ACTION_LABELS[facing_bet][action]}")
        return entries

    def _extra_state(self, terminal):
        return {"facingBet": bool(self.history) and self.history[-1] == "b"}


class LeducSession(GameSession):
    game = leduc

    def _log(self):
        entries = []
        prefix = ""
        for i, action in enumerate(leduc.render_history(self.history)):
            if action == "/":
                prefix = ""
                entries.append(f"Board card: {self.cards[2]}")
                continue
            actor = "You" if len(prefix) % 2 == self.human_seat else "Bot"
            entries.append(f"{actor} {self._action_phrase(prefix, action)}")
            prefix += action
        return entries

    def _action_phrase(self, round_history, action):
        """A bet and a raise are the same character; only the pot says which."""
        facing_bet = round_history.endswith("r")
        if action == "f":
            return "folded"
        if action == "c":
            return "called" if facing_bet else "checked"
        return "raised" if facing_bet else "bet"

    def _extra_state(self, terminal):
        put_in = leduc.contributions(self.history)
        human, bot = put_in[self.human_seat], put_in[1 - self.human_seat]
        extra = {
            "pot": sum(put_in),
            "youPutIn": human,
            "toCall": max(bot - human, 0),
            "boardCard": self.cards[2] if self._board_is_out() else None,
        }
        if not terminal:
            extra["raiseTo"] = bot + leduc.bet_size(self.history)
        return extra

    def _board_is_out(self):
        return "/" in leduc.render_history(self.history)


def render_meter(avg_strategy, info_set, alpha_labels=None):
    p_pass, p_bet = avg_strategy[info_set]
    alpha_html = ""
    if alpha_labels:
        alpha_html = f'<div class="meter-alpha">{alpha_labels[info_set]}</div>'
    return (
        '<div class="meter-item">'
        f'<span class="meter-label">{info_set}</span>'
        f'<div class="meter" style="--pct: {p_bet * 100:.1f}" '
        f'title="{info_set}: P(check/fold) = {p_pass:.3f}, P(bet/call) = {p_bet:.3f}">'
        f'<div class="meter-hole">{p_bet:.2f}</div>'
        "</div>"
        f"{alpha_html}"
        "</div>"
    )


def render_meter_grid(avg_strategy, info_sets, alpha_labels=None):
    return '<div class="meter-grid">' + "".join(
        render_meter(avg_strategy, s, alpha_labels) for s in info_sets
    ) + "</div>"


def render_strategy_tiers(avg_strategy, first_to_act_note=None, alpha_labels=None):
    # The three decision tiers of Kuhn poker's game tree, by history length:
    # history "" (first to act), history length 1 (second to act, split by
    # what they're facing), history "pb" (the first-to-act player's third
    # action, after being check-raised).
    note_html = f'<p class="tier-note">{first_to_act_note}</p>' if first_to_act_note else ""
    return f"""
    <div class="tier-row">
      <div class="strategy-tier">
        <div class="tier-title">First to act</div>
        {render_meter_grid(avg_strategy, ["J", "Q", "K"], alpha_labels)}
        {note_html}
      </div>
      <div class="strategy-tier">
        <div class="tier-title">Second to act</div>
        <div class="tier-subgroup">
          <div class="subgroup-label">Facing a check</div>
          {render_meter_grid(avg_strategy, ["Jp", "Qp", "Kp"], alpha_labels)}
        </div>
        <div class="tier-subgroup">
          <div class="subgroup-label">Facing a bet</div>
          {render_meter_grid(avg_strategy, ["Jb", "Qb", "Kb"], alpha_labels)}
        </div>
      </div>
      <div class="strategy-tier">
        <div class="tier-title">Third action (after check, bet)</div>
        {render_meter_grid(avg_strategy, ["Jpb", "Qpb", "Kpb"], alpha_labels)}
      </div>
    </div>
    """


def compute_convergence_series(game, train_fn, checkpoints, seeds):
    series = []
    for iterations in checkpoints:
        values = [exploitability(game, train_fn(game, iterations, rng=random.Random(seed))[1]) for seed in seeds]
        series.append((iterations, sum(values) / len(values)))
    return series


def _format_count(n):
    if n >= 1000:
        return f"{n / 1000:.0f}k" if n >= 10000 else f"{n / 1000:.1f}k"
    return str(round(n))


def _format_exploitability(v):
    if v >= 0.01:
        return f"{v:.2f}"
    if v >= 0.001:
        return f"{v:.3f}"
    return f"{v:.4f}"


def render_convergence_chart(series_by_algo, x_axis_title, aria_label, x_unit_label):
    """series_by_algo maps algo -> a list of (x, y) points, already sorted
    ascending by x. Axis bounds and tick marks are derived from the data
    itself: round powers of ten spanning whatever range is actually
    present."""
    width, height = 760, 340
    margin = {"left": 56, "right": 118, "top": 16, "bottom": 40}
    plot_w = width - margin["left"] - margin["right"]
    plot_h = height - margin["top"] - margin["bottom"]

    all_x = [x for series in series_by_algo.values() for x, _ in series]
    all_y = [y for series in series_by_algo.values() for _, y in series]
    x_min, x_max = min(all_x), max(all_x)
    y_min, y_max = min(all_y), max(all_y)
    log_x_min, log_x_max = math.log10(x_min), math.log10(x_max)
    log_y_min, log_y_max = math.log10(y_min), math.log10(y_max)

    def x_pos(value):
        t = (math.log10(value) - log_x_min) / (log_x_max - log_x_min) if log_x_max > log_x_min else 0.5
        return margin["left"] + t * plot_w

    def y_pos(value):
        t = (math.log10(value) - log_y_min) / (log_y_max - log_y_min) if log_y_max > log_y_min else 0.5
        return margin["top"] + (1 - t) * plot_h

    def round_ticks(v_min, v_max):
        ticks = []
        power = math.floor(math.log10(v_min))
        while power <= math.ceil(math.log10(v_max)):
            tick_value = 10**power
            if v_min * 0.9 <= tick_value <= v_max * 1.1:
                ticks.append(tick_value)
            power += 1
        return ticks

    y_ticks = round_ticks(y_min, y_max)
    x_ticks = round_ticks(x_min, x_max)

    parts = [f'<svg viewBox="0 0 {width} {height}" class="convergence-svg" role="img" aria-label="{aria_label}">']

    for tick in y_ticks:
        y = y_pos(tick)
        parts.append(f'<line class="chart-gridline" x1="{margin["left"]}" y1="{y:.1f}" x2="{width - margin["right"]}" y2="{y:.1f}" />')
        parts.append(f'<text class="chart-axis-label" x="{margin["left"] - 8}" y="{y:.1f}" text-anchor="end" dominant-baseline="middle">{_format_exploitability(tick)}</text>')

    for tick in x_ticks:
        x = x_pos(tick)
        parts.append(f'<text class="chart-axis-label" x="{x:.1f}" y="{height - margin["bottom"] + 18}" text-anchor="middle">{_format_count(tick)}</text>')

    parts.append(
        f'<text class="chart-axis-title" x="{margin["left"] + plot_w / 2:.1f}" y="{height - 6}" text-anchor="middle">{x_axis_title}</text>'
    )
    parts.append(
        f'<text class="chart-axis-title" transform="rotate(-90)" x="{-(margin["top"] + plot_h / 2):.1f}" y="16" text-anchor="middle">Exploitability</text>'
    )

    for algo, series in series_by_algo.items():
        color = ALGO_COLORS[algo]
        points = [(x_pos(x), y_pos(y)) for x, y in series]
        path = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(points))
        parts.append(f'<path class="chart-line" d="{path}" stroke="{color}" />')
        for (x_value, y_value), (x, y) in zip(series, points):
            parts.append(
                f'<circle class="chart-point" cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{color}">'
                f'<title>{ALGO_LABELS[algo]}: {_format_count(x_value)} {x_unit_label}, exploitability {y_value:.4f}</title>'
                "</circle>"
            )
        last_x, last_y = points[-1]
        parts.append(
            f'<text class="chart-line-label" x="{last_x + 8:.1f}" y="{last_y:.1f}" dominant-baseline="middle" fill="{color}">{ALGO_LABELS[algo]}</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)



# --- Leduc hold'em page -----------------------------------------------------


def leduc_betting_contexts():
    """Every non-terminal betting context, derived from the game rather than
    listed: six in round one, and thirty in round two as five ways round one
    can close crossed with the same six decision histories."""
    round_one, round_two = [], []
    stack = [""]
    while stack:
        history = stack.pop()
        if leduc.is_terminal(history):
            continue
        rendered = leduc.render_history(history)
        if "/" in rendered:
            continuation, _, decision = rendered.partition("/")
            round_two.append((continuation, decision, history))
        else:
            round_one.append((rendered, history))
        for action in leduc.legal_actions(history):
            stack.append(history + action)
    # Lexicographic order on the action string is tree order here: "", c,
    # cr, crr, r, rr. Sorting by length first puts "r" before "cr", which
    # reads as a jump back up the tree.
    round_one.sort(key=lambda item: item[0])
    round_two.sort(key=lambda item: (item[0], item[1]))
    return round_one, round_two


def render_action_bar(strategy, info_set, actions, is_pair=False):
    """One cell: the strategy at an information set as a stacked bar, in the
    order the actions are legal in."""
    probabilities = strategy.get(info_set, [1.0 / len(actions)] * len(actions))
    segments = "".join(
        f'<i class="a-{action}" style="width: {probability * 100:.2f}%"></i>'
        for action, probability in zip(actions, probabilities)
    )
    readout = ", ".join(
        f"{ACTION_WORDS[action]} {probability * 100:.0f}%"
        for action, probability in zip(actions, probabilities)
    )
    pair_class = " is-pair" if is_pair else ""
    return (
        f'<td><div class="bar{pair_class}" role="img" title="{info_set} &mdash; {readout}"'
        f' aria-label="{info_set}: {readout}">{segments}</div></td>'
    )


ACTION_WORDS = {"f": "fold", "c": "check/call", "r": "bet/raise"}


def _group_header(decision, history, colspan):
    """A column group's heading carries what is true of the whole group: the
    betting so far in this round, who is to act, and what they may do."""
    label = decision if decision else "open"
    player = leduc.current_player(history)
    actions = " ".join(leduc.legal_actions(history))
    return (
        f'<th class="grp gsep" scope="colgroup" colspan="{colspan}"><code>{label}</code>'
        f'<span class="grp-meta">P{player} &middot; {actions}</span></th>'
    )


def render_leduc_round_one(strategy):
    round_one, _ = leduc_betting_contexts()
    head = "".join(_group_header(decision, history, 1) for decision, history in round_one)
    rows = []
    for rank in leduc.RANKS:
        cells = []
        for _, history in round_one:
            actions = leduc.legal_actions(history)
            info_set = leduc.info_set(_leduc_cards(rank, leduc.RANKS[0], history), history)
            cell = render_action_bar(strategy, info_set, actions)
            cells.append(cell.replace("<td>", '<td class="gsep">', 1))
        rows.append(f'<tr><th class="priv" scope="row">{rank}</th>{"".join(cells)}</tr>')
    return (
        '<div class="plate-scroll"><table class="plate">'
        f'<thead><tr><th></th>{head}</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


def render_leduc_round_two(strategy):
    _, round_two = leduc_betting_contexts()
    continuations = sorted({c for c, _, _ in round_two})
    decisions = sorted({d for _, d, _ in round_two})

    by_context = {(c, d): h for c, d, h in round_two}
    first_continuation = continuations[0]

    head_groups = "".join(
        _group_header(decision, by_context[(first_continuation, decision)], 3) for decision in decisions
    )
    sub = "".join(
        f'<th class="sub{" gsep" if i == 0 else ""}" scope="col">{rank}</th>'
        for _ in decisions
        for i, rank in enumerate(leduc.RANKS)
    )

    body = []
    for continuation in continuations:
        for row_index, private in enumerate(leduc.RANKS):
            cells = []
            for decision in decisions:
                history = by_context[(continuation, decision)]
                actions = leduc.legal_actions(history)
                for i, public in enumerate(leduc.RANKS):
                    cell = render_action_bar(
                        strategy,
                        leduc.info_set(_leduc_cards(private, public, history), history),
                        actions,
                        is_pair=(private == public),
                    )
                    cells.append(cell.replace("<td>", '<td class="gsep">', 1) if i == 0 else cell)
            row_class = ' class="rsep"' if row_index == 0 and continuation != first_continuation else ""
            label = (
                f'<th class="cont" scope="rowgroup" rowspan="3"><code>{continuation}/</code></th>' if row_index == 0 else ""
            )
            body.append(f"<tr{row_class}>{label}<th class=\"priv\" scope=\"row\">{private}</th>{''.join(cells)}</tr>")

    return (
        '<div class="plate-scroll"><table class="plate">'
        f'<thead><tr><th colspan="2" rowspan="2"></th>{head_groups}</tr>'
        f"<tr>{sub}</tr></thead>"
        f'<tbody>{"".join(body)}</tbody></table></div>'
    )


def _leduc_cards(private, public, history):
    """A deal in which the player to act at `history` holds `private`."""
    other = next(r for r in leduc.RANKS if r != private and r != public)
    if leduc.current_player(history) == 0:
        return (private, other, public)
    return (other, private, public)



def render_leduc_plates(strategy):
    """Both plates for one algorithm: round one's 18 information sets, then
    round two's 270."""
    return (
        '<div class="plate-panel">'
        '<div class="plate-title">Round one &middot; 18 information sets</div>'
        '<p class="plate-note">No public card yet. Rows are the private card held, columns are how the '
        "betting has gone so far.</p>"
        f"{render_leduc_round_one(strategy)}"
        "</div>"
        '<div class="plate-panel">'
        '<div class="plate-title">Round two &middot; 270 information sets</div>'
        '<p class="plate-note">Each block of nine is one betting situation: the private card held down the '
        "side, the public card along the top. The row groups are the five ways round one can close, the "
        "column groups are the betting since. Ringed cells are where the private card pairs the board. Only "
        "one player can hold that, so it always wins at showdown, and folding it is never right.</p>"
        f"{render_leduc_round_two(strategy)}"
        "</div>"
    )


def compute_node_series(game, train_fn, checkpoints, seeds):
    """Exploitability against nodes touched rather than iterations. On Leduc
    the two are not interchangeable: MCCFR samples the opponent's actions, so
    it does less work per iteration than the full-traversal algorithms and an
    iteration-based chart hides exactly the advantage worth showing."""
    series = []
    for iterations in checkpoints:
        nodes, values = [], []
        for seed in seeds:
            counter = [0]
            _, strategy = train_fn(game, iterations, rng=random.Random(seed), node_counter=counter)
            nodes.append(counter[0])
            values.append(exploitability(game, strategy))
        series.append((sum(nodes) / len(nodes), sum(values) / len(values)))
    return series


def render_verification_rows(trained):
    rows = []
    for algo in LEDUC_ALGORITHMS:
        strategy = trained[algo]["strategy"]
        value = profile_value(leduc, strategy)
        rows.append(
            f"<tr><td>{ALGO_LABELS[algo]}</td>"
            f'<td class="num">{value:+.4f}</td>'
            f'<td class="num">{abs(value - LEDUC_PUBLISHED_VALUE):.4f}</td>'
            f'<td class="num">{exploitability(leduc, strategy):.4f}</td>'
            f'<td class="num">{trained[algo]["nodes_per_iteration"]:.0f}</td></tr>'
        )
    return "".join(rows)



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
      <p class="lede">CFR solutions for Poker, building from the simplified versions below.</p>
    </header>
    <main>
      <ul class="project-list">
        <li>
          <a class="project-row" href="/pages/kuhn-poker">
            <span class="pr-n">01</span>
            <span class="pr-main">
              <span class="pr-title">Kuhn Poker</span>
              <span class="pr-desc">CFR, CFR+, and predictive RM+, trained side by side and verified against Kuhn's -1/18 closed-form equilibrium. Play a hand against any of the trained bots.</span>
            </span>
            <span class="pr-cat">CFR</span>
          </a>
        </li>
        <li>
          <a class="project-row" href="/pages/leduc-holdem">
            <span class="pr-n">02</span>
            <span class="pr-main">
              <span class="pr-title">Leduc Hold'em</span>
              <span class="pr-desc">Two betting rounds and a public card, so all 288 information sets shown at once. The same four algorithms, checked against the published equilibrium value.</span>
            </span>
            <span class="pr-cat">CFR</span>
          </a>
        </li>
      </ul>
    </main>
  </div>
</body>
</html>
"""


KUHN_PAGE_TEMPLATE = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kuhn Poker</title>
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
      <h1>Kuhn Poker</h1>
      <p class="lede">A toy game of only three cards and 12 information sets. We build a
      basis for trained strategies against a known closed-form equilibrium.</p>
    </header>

    <h2>Rules</h2>
    <p>Each player antes 1 chip and is dealt one card. The first player to act may check
    or bet 1 chip. The second player can respond by calling or folding to the bet, or
    betting themselves if player one has checked. A check back or a called bet means
    showdown, in which the higher card wins the pot. Otherwise, a fold forfeits the pot
    to the bettor.</p>

    <h2>Trained strategy</h2>
    <div class="algo-tabs">
      <button class="tab-btn is-active" type="button" data-algo="vanilla">CFR</button>
      <button class="tab-btn" type="button" data-algo="cfr_plus">CFR+</button>
      <button class="tab-btn" type="button" data-algo="predictive">Predictive RM+</button>
      <button class="tab-btn" type="button" data-algo="equilibrium">Equilibrium</button>
    </div>

    <div data-algo-panel="vanilla">
      <p class="caption">{vanilla_iterations} chance-sampled iterations. Average game value
      to the first-to-act player: <span class="readout"><b>{vanilla_avg_value:.4f}</b></span>
      (known equilibrium: -1/18 &asymp; -0.0556).</p>
    </div>
    <div data-algo-panel="cfr_plus" hidden>
      <p class="caption">{cfr_plus_iterations} chance-sampled iterations, weighted
      averaging. Average game value to the first-to-act player:
      <span class="readout"><b>{cfr_plus_avg_value:.4f}</b></span>
      (known equilibrium: -1/18 &asymp; -0.0556).</p>
    </div>
    <div data-algo-panel="predictive" hidden>
      <p class="caption">{predictive_iterations} chance-sampled iterations, predictive
      regret matching+. Average game value to the first-to-act player:
      <span class="readout"><b>{predictive_avg_value:.4f}</b></span>
      (known equilibrium: -1/18 &asymp; -0.0556).</p>
    </div>
    <div data-algo-panel="equilibrium" hidden>
      <p class="caption">Kuhn's exact closed-form solution, shown for
      comparison. Game value to the first-to-act player:
      <span class="readout"><b>-0.0556</b></span> (-1/18 exactly).</p>
    </div>
    <div class="notation-key">
      <span><code>p</code> = pass (check if first to act, fold if facing a bet)</span>
      <span><code>b</code> = bet (bet if first to act, call if facing a bet)</span>
      <span>Info set label = card dealt + history so far</span>
    </div>

    <div class="meter-legend">
      <span class="legend-item"><span class="swatch fill"></span>P(bet / call)</span>
      <span class="legend-item"><span class="swatch track"></span>P(check / fold)</span>
    </div>

    <div data-algo-panel="vanilla">{vanilla_tiers}</div>
    <div data-algo-panel="cfr_plus" hidden>{cfr_plus_tiers}</div>
    <div data-algo-panel="predictive" hidden>{predictive_tiers}</div>
    <div data-algo-panel="equilibrium" hidden>{equilibrium_tiers}</div>

    <h2>Play a hand</h2>
    <div class="play-algo-switch">
      <span class="play-algo-switch-label">Opponent</span>
      <div class="algo-tabs algo-tabs-compact">
        <button class="tab-btn is-active" type="button" data-algo="vanilla">CFR</button>
        <button class="tab-btn" type="button" data-algo="cfr_plus">CFR+</button>
        <button class="tab-btn" type="button" data-algo="predictive">Predictive RM+</button>
        <button class="tab-btn" type="button" data-algo="equilibrium">Equilibrium</button>
      </div>
    </div>
    <div class="table-felt">
      <div class="table-layout">
        <div class="table-left">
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
          <div class="play-controls">
            <button class="btn-loud btn-deal" id="deal">Deal</button>
            <button class="btn-loud btn-passive" id="act-p" disabled>Check</button>
            <button class="btn-loud btn-aggressive" id="act-b" disabled>Bet</button>
          </div>
        </div>
        <div class="table-right">
          <div class="play-log" id="log">Click &quot;Deal&quot; to start.</div>
          <div class="play-result" id="result"></div>
          <div class="chip-tally">
            <div class="chip-total" id="chip-total"><span class="chip-total-label">Running total</span>0</div>
          </div>
        </div>
      </div>
    </div>

    <h2>How it works</h2>
    <div data-algo-panel="vanilla">
      <div class="algo-explainer">
        <h3>The concept</h3>
        <p>CFR computes an approximate Nash equilibrium for a two-player zero-sum
        extensive-form game. A single evolving strategy plays itself many times,
        adjusting after each iteration based on regret. The naive way to do this would be
        to flatten the game into a normal-form payoff matrix and run standard regret
        matching on that, but a flattened version would have every variation of every
        strategy listed as a separate entry, creating an unreasonable explosion in size.
        A normal-form strategy prescribes one action for every information set a player
        could ever reach, so the number of pure strategies is the product of each
        information set's branching factor. CFR's contribution is avoiding that
        flattening by running regret matching directly on the game tree. It can bound the
        whole game's regret with one independent regret minimizer per information
        set.</p>

        <h3>Sequential Regret Matching</h3>
        <p>Regret matching starts in the simpler setting of one-shot games (Hart &amp;
        Mas-Colell 2000). Play an action, see the outcome, then ask of every action you
        did not take how much better it would have done. That difference is its regret.
        Add each one to a running total, and on the next round play every action in
        proportion to its positive cumulative regret, falling back to uniform random when
        none of them are positive.</p>
        <p>Neller &amp; Lanctot's own rock-paper-scissors example runs it once. Play rock,
        opponent plays paper, you lose. Regret for paper is
        <code>u(paper,paper) - u(rock,paper) = 0 - (-1) = 1</code>. Regret for scissors
        is <code>u(scissors,paper) - u(rock,paper) = 1 - (-1) = 2</code>. Cumulative
        regret is now (0, 1, 2), so the next play samples rock, paper, and scissors
        with probability (0, 1/3, 2/3).</p>
        <p>Run this for both players and the average of the strategies played over time
        converges to a Nash equilibrium, even though no single iteration's strategy does.
        This is a one-shot, simultaneous-move result. Kuhn poker is sequential, and a
        player only sees their own information sets, not the full history. Getting from
        regret matching on one-shot games to regret matching on a whole extensive-form
        game tree is CFR's actual content.</p>

        <h3>Formal terminology</h3>
        <p>A history <code>h</code> is a sequence of actions from the root. An
        information set <code>I</code> groups histories a player cannot tell apart, which
        here means the player's own card plus the public betting history so far, e.g.
        <code>Kpb</code>. The counterfactual reach probability of <code>I</code> strips
        out the player's own contribution to reaching that information set, treating the
        player as having intentionally tried to get there with probability 1, and counts
        only what chance and the opponent contributed. The counterfactual value of a
        strategy at a history sums the utility of every way play could finish from
        there, weighted by that counterfactual reach probability. The counterfactual
        regret of not taking action <code>a</code> is the counterfactual value had the
        player committed to <code>a</code>, minus what the strategy actually got. Summed
        over histories in the same information set and over iterations, that is
        cumulative regret.</p>
        <p>Feeding the positive part of cumulative regret into the same regret-matching
        update as rock-paper-scissors gives the next iteration's strategy at that
        information set (Neller &amp; Lanctot's Equation 5). The governing theorem
        (Zinkevich et al. 2007) is that minimizing regret this way, independently at
        every information set, bounds the player's overall regret for the whole game.
        Local, cheap, per-information-set updates are provably sufficient, and the
        exponential normal-form game never has to be built at all.</p>

        <h3>Training Loop</h3>
        <p>Algorithm 1 is a recursive tree walk that, at a terminal node, returns the
        payoff; at a chance node, samples an outcome and recurses; and at a decision
        node, recurses into each legal action, weights the results by the current
        strategy to get the node's value, and updates the owning player's cumulative
        regret and cumulative strategy sum. The paper's own worked Kuhn poker code
        (not the more general pseudocode) samples the chance node once per iteration
        (a fresh deal, before the walk starts) rather than branching over it, and
        updates whichever player owns the current node in one single pass rather than
        one pass per player. This implementation follows that worked version exactly:</p>
        <pre class="codeblock"><code># At each decision node, after this iteration's strategy is computed via regret matching:
own_reach = p0 if player == 0 else p1
for i in range(len(ACTIONS)):
    strat_sum[i] += own_reach * strategy[i]      # time-average of what I actually played

action_utils = [...]                              # recurse each action, updating reach
node_util = sum(strategy[i] * action_utils[i] for i in range(len(ACTIONS)))

opponent_reach = p1 if player == 0 else p0
for i in range(len(ACTIONS)):
    regrets[i] += opponent_reach * (action_utils[i] - node_util)  # counterfactual regret</code></pre>
        <p>The asymmetry is deliberate: regret asks how much would have been gained by
        deviating here, counting only how the rest of the world (opponent and chance)
        behaved, since the player's own reach shouldn't weight a hypothetical about the
        player's own choice, hence <code>opponent_reach</code>. The strategy sum is
        building a real time-average of what the player actually did, weighted by how
        often the player actually shows up at this information set, hence
        <code>own_reach</code>.</p>

        <h3>Averaging Strategy</h3>
        <p>The current strategy bounces around a lot iteration to iteration: a bad run
        can temporarily dominate an information set's regret sum and swing play toward
        something that would never survive at equilibrium. What the regret bound
        actually guarantees convergence of is the time-averaged strategy, normalized
        over all iterations, which is why <code>train()</code> only normalizes
        <code>strategy_sum</code> into the reported average at the very end, rather than
        ever reporting the live, per-iteration <code>strategy</code> array.</p>
      </div>
    </div>
    <div data-algo-panel="cfr_plus" hidden>
      <div class="algo-explainer">
        <h3>The concept</h3>
        <p>CFR+ (Tammelin 2014) keeps CFR's structure exactly and adds two changes,
        neither of which changes the equilibrium it converges to, only how fast it gets
        there. Tammelin's own results show the average strategy converging an order of
        magnitude or more faster than CFR.</p>

        <h3>Regret-matching+</h3>
        <p>Base CFR lets cumulative regret go negative and stay negative; a bad run has
        to be fully worked off, one update at a time, before that action is favored
        again. Regret-matching+ floors cumulative regret at zero immediately after every
        update instead of only when turning regret into a strategy, so recovery is
        immediate rather than gradual:</p>
        <pre class="codeblock"><code># Base CFR: cumulative regret can go negative and stay negative
regrets[i] += opponent_reach * (action_utils[i] - node_util)

# CFR+: floor cumulative regret at zero after every single update
regrets[i] = max(regrets[i] + opponent_reach * (action_utils[i] - node_util), 0.0)</code></pre>

        <h3>Weighted averaging</h3>
        <p>Base CFR gives every iteration equal weight in the average strategy, including
        the earliest ones, which are also the noisiest since regret has barely
        accumulated yet. Weighted averaging instead weights each iteration's contribution
        by the iteration number itself, so later, more-informed iterations count for more:</p>
        <pre class="codeblock"><code># Base CFR: every iteration counts equally toward the average
strat_sum[i] += own_reach * strategy[i]

# CFR+: weight by iteration number t (Tammelin's w^T = max(T - d, 0), here d = 0)
strat_sum[i] += own_reach * strategy[i] * weight</code></pre>
      </div>
    </div>
    <div data-algo-panel="predictive" hidden>
      <div class="algo-explainer">
        <h3>The concept</h3>
        <p>Predictive RM+ (Farina, Kroer, Sandholm 2020) keeps CFR+'s structure and adds
        one further change: before computing this iteration's strategy, cumulative
        regret is temporarily nudged by a prediction of what this iteration's regret
        will look like, then the real, persisted regret is updated afterward using what
        actually happened, exactly as in plain CFR+. A wrong prediction only affects
        which strategy gets played this one iteration; it can never corrupt the running
        total. The prediction used here is simply the actual regret observed the last
        time this information set was visited.</p>

        <h3>Predicting regret</h3>
        <p>CFR+ computes this iteration's strategy from the regret accumulated so far.
        Predictive RM+ computes it from that same accumulated regret plus a guess at
        what is about to be added to it:</p>
        <pre class="codeblock"><code># CFR+: this iteration's strategy comes from accumulated regret alone
strategy = get_strategy(regrets)

# Predictive RM+: bias it with a prediction of this iteration's regret,
# taken to be the last observed regret at this same information set
prediction = predicted_regret.get(info_set, [0.0, 0.0])
strategy = get_strategy([regrets[i] + prediction[i] for i in range(len(ACTIONS))])</code></pre>
        <p>After the real outcome is known, the persisted regret is updated exactly as
        in CFR+ (using the actual outcome, not the prediction), and the prediction for
        next time is simply remembered:</p>
        <pre class="codeblock"><code># Same regret-matching+ update as CFR+, using the real outcome
regrets[i] = max(regrets[i] + opponent_reach * (action_utils[i] - node_util), 0.0)

# Remember this iteration's real regret as next visit's prediction
predicted_regret[info_set] = [opponent_reach * (action_utils[i] - node_util) for i in range(len(ACTIONS))]</code></pre>

        <h3>A caveat worth stating plainly</h3>
        <p>The paper reports predictive RM+ beating CFR+ by orders of magnitude, almost
        certainly measured with an exact tree walk where every information set is
        revisited every iteration. This page's algorithms are all chance-sampled (one
        random deal per iteration), so any given information set is only visited some
        fraction of the time, making the prediction ("this will look like last visit")
        noticeably staler. Measured directly here, a single training run is not
        reliably faster than CFR+, close to a coin flip at a fixed iteration budget, but
        averaged over many training runs there is a real, modest, and consistent edge
        that grows with the iteration budget.</p>
      </div>
    </div>
    <div data-algo-panel="equilibrium" hidden>
      <div class="algo-explainer">
        <h3>Alpha, the free parameter</h3>
        <p>The label under each meter above gives that information set's probability in
        closed form. Most are fixed numbers. Three of them are written in terms of
        alpha, the rate at which the first-to-act player bluff-bets a Jack. Any alpha
        from 0 to 1/3 produces an equally good equilibrium, all of them worth exactly
        -1/18 and all of them unexploitable. The upper bound is not a stylistic choice.
        A King has to bet three times as often as a Jack bluffs, so alpha above 1/3
        would require a probability above 1.</p>

        <h3>Absolute Strategies</h3>
        <p>Seven of the twelve information sets are pure, always taking the same action.
        Five of those are settled by the showdown alone. A Jack loses every showdown, so
        calling a bet with one only adds a chip to a pot it cannot win. A King wins every
        showdown, so calling with one never loses, and betting it when checked to only
        adds money when the opponent calls.</p>
        <p>The other two are the Queen never betting, in either seat. Betting a Queen only
        gets called by a King, which beats it, and only folds out a Jack, which it already
        beats at showdown. So the bet loses an extra chip against the hand that has it
        beaten and wins nothing extra against the hand it has beaten. A Queen collects
        more by checking and letting the showdown happen, worth 1/6 of a chip more per
        hand at every alpha.</p>

        <h3>Mixed Strategies</h3>
        <p>A mixed probability is never chosen to help the player using it. At a genuine
        mix, both actions already pay the same, so the number exists to hold some other
        decision at break-even.</p>
        <p>Both Queen-facing-a-bet spots work out the same way. Calling 1 chip into a
        3-chip pot needs to win 1 time in 4 to break even, so a Queen is indifferent
        exactly when the bettor's range is 1/4 bluffs. That single requirement fixes two
        of the numbers above. The first-to-act player bets a Jack at alpha and a King at
        3 times alpha, which is a 1 to 3 ratio at any alpha. The second-to-act player
        bluffs a Jack at 1/3 and bets a King at 1, the same ratio.</p>
        <pre class="codeblock"><code># A Queen facing a bet, in both spots, is indifferent at a 1/4 bluff share
P(bluff | bet)  = 1/4        ->  EV(call) = 1/4*(+2) + 3/4*(-2) = -1
                                 EV(fold) = -1

# which is what pins the two betting ratios
first  to act:  bet(J) = alpha,  bet(K) = 3*alpha   ->  bluff share = 1/4
second to act:  bet(J) = 1/3,    bet(K) = 1         ->  bluff share = 1/4</code></pre>
        <p>Those two Queens then hold up everything else. The second-to-act Queen calling
        a bet 1/3 of the time is exactly what leaves the first-to-act player indifferent
        at both cards it mixes, a Jack and a King. That indifference is why alpha is free
        in the first place. The first-to-act player has no preference at either card, so
        any betting rate works, as long as the 1 to 3 ratio holds so the Queen stays
        indifferent too.</p>
        <pre class="codeblock"><code># A King never loses a showdown and never folds, so every ending pays either
# +1 (just the opponent's ante) or +2 (that ante plus a second chip). Its EV
# is therefore 1 + P(a second chip goes in). Each line collects that chip
# from a different card, at the same 1/3 rate, so the two come out equal.
EV(bet,   K) = 1/2 * 1               + 1/2 * (1/3*2 + 2/3*1) = 7/6
#                    Jack folds              Queen calls 1/3
EV(check, K) = 1/2 * (1/3*2 + 2/3*1) + 1/2 * 1               = 7/6
#                    Jack bluffs 1/3         Queen checks back

# A Jack loses the ante either way it reaches a showdown, so checking is a
# flat -1. Betting only profits when the Queen folds, and calling 1/3 of the
# time is exactly the rate that makes that steal break even, while the King
# always calls and collects the extra chip.
EV(bet,   J) = 1/2 * (2/3*1 + 1/3*-2) + 1/2 * -2 = -1
#                    Queen folds 2/3          King always calls
EV(check, J) = 1/2 * -1               + 1/2 * -1 = -1
#                    Queen checks, showdown      King bets, Jack folds</code></pre>
        <p>The last number, the first-to-act Queen calling at alpha + 1/3, is what keeps
        the opponent indifferent about bluffing a Jack. Walk that spot through. The
        opponent holds a Jack, the first-to-act player has checked, and the choice is to
        bluff or check back. Against a Queen there are three ways it can end.</p>
        <pre class="codeblock"><code>#     check back, showdown -> -1    bluff, Queen folds -> +1
#                                   bluff, Queen calls -> -2
EV(bluff | Queen) = (1 - Qpb)*(+1) + Qpb*(-2) = 1 - 3*Qpb
EV(check | Queen) = -1

# The bluff's gain over checking is the difference between those two:
gain vs Queen = (1 - 3*Qpb) - (-1) = 2 - 3*Qpb

# Against a King the bluff is always called, -2 instead of checking's -1:
loss vs King  = (-2) - (-1) = -1</code></pre>
        <p>Alpha decides how often each of those two cards is actually there. A Queen
        always checks, but a King only checks 1 minus 3 alpha of the time, so raising
        alpha pulls Kings out of the checking range and leaves more Queens behind. That
        makes bluffing better, and the Queen has to call more to cancel it out.</p>
        <pre class="codeblock"><code># Both cards start equally likely, then Bayes reweights them by how often
# each one actually produces the check that was just seen:
P(check | Queen) = 1                 P(check | King) = 1 - 3*alpha

                      P(Queen) * P(check | Queen)
P(Queen | checked) = -----------------------------------------------------
                      P(Queen)*P(check | Queen) + P(King)*P(check | King)

                              (1/2) * 1                        1
                   = ------------------------------  =  -----------------
                      (1/2)*1 + (1/2)*(1 - 3*alpha)      1 + (1 - 3*alpha)

# The equal 1/2 priors cancel, so each posterior is just one card's checking
# rate over the sum of both, and that sum is the 2 - 3*alpha denominator:
P(Queen | checked) = 1 / (2 - 3*alpha)
P(King  | checked) = (1 - 3*alpha) / (2 - 3*alpha)

# Indifference is where that gain and that loss exactly cancel:
P(Queen | checked)*(2 - 3*Qpb) = P(King | checked)*1
                    2 - 3*Qpb  = 1 - 3*alpha
                          Qpb  = alpha + 1/3</code></pre>
        <p>At alpha = 1/3 every King bets, so a check is always a Queen. Nothing is left
        to punish the bluff, and the Queen has to erase the bluff's entire edge alone by
        calling 2/3.</p>
      </div>
    </div>

    <h2>Convergence</h2>
    <p class="caption">Each stage's whole point is reaching this same trained strategy
    faster, not a different one. Exploitability (Nash gap) versus training iterations,
    averaged across {convergence_seeds} seeds per point; lower is closer to equilibrium.</p>
    <div class="chart-legend">
      <span class="legend-item"><span class="swatch" style="background: {vanilla_color};"></span>CFR</span>
      <span class="legend-item"><span class="swatch" style="background: {cfr_plus_color};"></span>CFR+</span>
      <span class="legend-item"><span class="swatch" style="background: {predictive_color};"></span>Predictive RM+</span>
    </div>
    <div class="chart-frame">
      {convergence_chart}
    </div>

    <h2>References</h2>
    <div data-algo-panel="vanilla">
      <ul class="refs">
        <li>
          <span class="ref-title">Kuhn, H. W. (1950). Simplified Two-Person Poker.</span>
          <span class="ref-meta">In <em>Contributions to the Theory of Games</em>, Vol. I, pp. 97&ndash;103. Princeton University Press. Origin of the game and the -1/18 equilibrium value; confirmed via <a href="https://gki.informatik.uni-freiburg.de/teaching/ss18/gametheory/gametheory10.pdf">Nebel &amp; Mattm&uuml;ller, Game Theory: Poker (Albert-Ludwigs-Universit&auml;t Freiburg)</a>, since no free full text of the original was located.</span>
        </li>
        <li>
          <span class="ref-title"><a href="https://modelai.gettysburg.edu/2013/cfr/cfr.pdf">Neller, T. W., &amp; Lanctot, M. (2013). An Introduction to Counterfactual Regret Minimization.</a></span>
          <span class="ref-meta">Section 3.4 / Algorithm 1: the CFR training-loop pseudocode CFR here follows line-for-line, applied to the Kuhn poker worked example.</span>
        </li>
      </ul>
    </div>
    <div data-algo-panel="cfr_plus" hidden>
      <ul class="refs">
        <li>
          <span class="ref-title">Kuhn, H. W. (1950). Simplified Two-Person Poker.</span>
          <span class="ref-meta">In <em>Contributions to the Theory of Games</em>, Vol. I, pp. 97&ndash;103. Princeton University Press. Origin of the game and the -1/18 equilibrium value; confirmed via <a href="https://gki.informatik.uni-freiburg.de/teaching/ss18/gametheory/gametheory10.pdf">Nebel &amp; Mattm&uuml;ller, Game Theory: Poker (Albert-Ludwigs-Universit&auml;t Freiburg)</a>, since no free full text of the original was located.</span>
        </li>
        <li>
          <span class="ref-title"><a href="https://arxiv.org/abs/1407.5042">Tammelin, O. (2014). Solving Large Imperfect Information Games Using CFR+.</a></span>
          <span class="ref-meta">Section 2 / Algorithm 1: regret-matching+ and weighted averaging, as implemented here. This implementation keeps vanilla CFR's simultaneous-update traversal rather than Algorithm 1's alternating-update structure.</span>
        </li>
      </ul>
    </div>
    <div data-algo-panel="predictive" hidden>
      <ul class="refs">
        <li>
          <span class="ref-title">Kuhn, H. W. (1950). Simplified Two-Person Poker.</span>
          <span class="ref-meta">In <em>Contributions to the Theory of Games</em>, Vol. I, pp. 97&ndash;103. Princeton University Press. Origin of the game and the -1/18 equilibrium value; confirmed via <a href="https://gki.informatik.uni-freiburg.de/teaching/ss18/gametheory/gametheory10.pdf">Nebel &amp; Mattm&uuml;ller, Game Theory: Poker (Albert-Ludwigs-Universit&auml;t Freiburg)</a>, since no free full text of the original was located.</span>
        </li>
        <li>
          <span class="ref-title"><a href="https://arxiv.org/abs/2007.14358">Farina, G., Kroer, C., &amp; Sandholm, T. (2020). Faster Game Solving via Predictive Blackwell Approachability.</a></span>
          <span class="ref-meta">Sections 5 to 6, Algorithm 5: predictive regret-matching+, connected to Blackwell approachability (Blackwell 1956) via online mirror descent. This implementation adds only the prediction on top of the existing CFR+ module rather than the paper's full PCFR+ benchmark algorithm (which also uses alternating updates and quadratic averaging).</span>
        </li>
      </ul>
    </div>
    <div data-algo-panel="equilibrium" hidden>
      <ul class="refs">
        <li>
          <span class="ref-title">Kuhn, H. W. (1950). Simplified Two-Person Poker.</span>
          <span class="ref-meta">In <em>Contributions to the Theory of Games</em>, Vol. I, pp. 97&ndash;103. Princeton University Press. Origin of the game, its equilibrium family, and the -1/18 value; confirmed via <a href="https://gki.informatik.uni-freiburg.de/teaching/ss18/gametheory/gametheory10.pdf">Nebel &amp; Mattm&uuml;ller, Game Theory: Poker (Albert-Ludwigs-Universit&auml;t Freiburg)</a>, since no free full text of the original was located.</span>
        </li>
        <li>
          <span class="ref-title"><a href="https://en.wikipedia.org/wiki/Kuhn_poker">Kuhn poker.</a></span>
          <span class="ref-meta">Source for the exact equilibrium formula shown on this tab (the alpha parameter and both players' probabilities), used since Kuhn 1950 itself is unavailable. Not taken on faith: the strategy shown here is independently checked for zero exploitability and a -1/18 game value.</span>
        </li>
      </ul>
    </div>

    <div class="site-footer">
      <span class="credit">Part of a counterfactual regret minimization research project.</span>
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

function resetPlayArea() {{
  const humanCardEl = document.getElementById("human-card");
  humanCardEl.className = "card-back";
  humanCardEl.innerHTML = "";
  const botCardEl = document.getElementById("bot-card");
  botCardEl.className = "card-back";
  botCardEl.innerHTML = "";
  document.getElementById("human-dealer").style.display = "none";
  document.getElementById("bot-dealer").style.display = "none";
  document.getElementById("log").textContent = 'Click "Deal" to start.';
  document.getElementById("result").textContent = "";
  document.getElementById("act-p").disabled = true;
  document.getElementById("act-b").disabled = true;
}}

document.querySelectorAll(".tab-btn").forEach((btn) => {{
  btn.addEventListener("click", async () => {{
    const algo = btn.dataset.algo;
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("is-active", b.dataset.algo === algo));
    document.querySelectorAll("[data-algo-panel]").forEach((el) => {{
      el.hidden = el.dataset.algoPanel !== algo;
    }});
    const state = await postJSON("/api/kuhn/select-algorithm", {{algorithm: algo}});
    resetPlayArea();
    renderChipTally(state.runningTotal);
  }});
}});

document.getElementById("deal").addEventListener("click", async () => {{
  render(await postJSON("/api/kuhn/new-hand"));
}});
document.getElementById("act-p").addEventListener("click", async () => {{
  render(await postJSON("/api/kuhn/act", {{action: "p"}}));
}});
document.getElementById("act-b").addEventListener("click", async () => {{
  render(await postJSON("/api/kuhn/act", {{action: "b"}}));
}});
</script>
</body>
</html>
"""



LEDUC_PAGE_TEMPLATE = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Leduc Hold'em &middot; CFR</title>
<link rel="stylesheet" href="/styles/tokens.css">
<link rel="stylesheet" href="/styles/system.css">
<link rel="stylesheet" href="/styles/components.css">
<link rel="stylesheet" href="/styles/leduc.css">
</head>
<body class="ui leduc-page">
  <div class="container">
    <a class="back-link" href="/">&larr; All explainers</a>
    <header class="page-head">
      <div class="eyebrow">// Leduc Hold'em</div>
      <h1>Every information set at once</h1>
      <p class="lede">Leduc hold'em is poker cut down until it can be solved exactly and no further. Six
      cards, two betting rounds, one card face up in the middle. That leaves 288 information sets, against
      Kuhn poker's 12: too many to label one at a time, few enough to draw all of them. Below is the whole
      strategy each algorithm learned, one cell per information set, after {iterations} iterations.</p>
    </header>

    <main>
    <section>
      <h2>The game</h2>
      <p>Heads-up limit hold'em has 3.19 &times; 10<sup>14</sup> points where a player has to decide
      something, and the no-limit game is far larger again, so research on solving poker needs something
      smaller to be right about first. Kuhn poker, one card each and one round of betting, has 12 of them:
      small enough to check by hand, but too small to have much poker in it, with no board, no second
      round, and nothing to draw to. Leduc adds the two things that make hold'em hold'em, a community card
      and a second betting round, and stops there. Southey and colleagues introduced it in 2005 for exactly
      that purpose, and it has been a standard test game since.</p>

      <div class="rules-layout">
        <ol class="hand-sequence">
          <li>
            <span class="step-label">Ante</span>
            <span class="step-body">Both players put in 1. The pot starts at 2.</span>
          </li>
          <li>
            <span class="step-label">Deal</span>
            <span class="step-body">One private card each, from a six-card deck: two each of J, Q and K.
            You see yours, not theirs.</span>
          </li>
          <li>
            <span class="step-label">Round one</span>
            <span class="step-body">Check or bet 2. Facing a bet you may fold, call, or raise to 4. One
            raise, then the betting is capped.</span>
          </li>
          <li>
            <span class="step-label">The board</span>
            <span class="step-body">One card turned face up, from the four still in the deck. Both players
            see it.</span>
          </li>
          <li>
            <span class="step-label">Round two</span>
            <span class="step-body">The same again at 4 a bet instead of 2.</span>
          </li>
          <li>
            <span class="step-label">Showdown</span>
            <span class="step-body">A private card matching the board's rank makes a pair and wins. With no
            pair, the higher card wins. Same rank splits, which happens: there are two of each.</span>
          </li>
        </ol>

        <table class="data-table facts-table">
          <tbody>
            <tr><td>Deck</td><td class="num">6 cards, J Q K &times; 2</td></tr>
            <tr><td>Ante</td><td class="num">1 each</td></tr>
            <tr><td>Bet size</td><td class="num">2, then 4</td></tr>
            <tr><td>Raises</td><td class="num">1 per round</td></tr>
            <tr><td>Biggest pot</td><td class="num">26</td></tr>
            <tr><td>Deals</td><td class="num">120</td></tr>
            <tr><td>Information sets</td><td class="num">288</td></tr>
          </tbody>
        </table>
      </div>

      <p>Only one player can ever hold the pair, since the board takes one of the two cards of its rank and
      leaves a single one to be dealt. So a pair is the nuts: it cannot lose, and folding it is never right.
      That is a rule worth remembering when reading the grids below, where those hands are ringed.</p>

      <div class="callout">
        <div class="callout-label">One rule the source paper leaves out</div>
        <div class="callout-body">Southey et al. give the deck, the rounds, the bet sizes and the raise cap,
        but never say what beats what at showdown; the word "pair" does not appear in the paper. The rule
        used here is the one everyone else uses, and the evidence for it is indirect but strong: with it,
        the trained strategies land on the published equilibrium value, and without it they do not.</div>
      </div>
    </section>

    <section>
      <h2>How to read a cell</h2>
      <div class="notation-key">
        <span><code>f</code> fold &middot; <code>c</code> check or call &middot; <code>r</code> bet or raise</span>
        <span><code>/</code> the board card is turned over</span>
      </div>
      <p>Every cell is one information set: everything a player knows when it is their turn, which is their
      own private card, the public card if it has been revealed, and the betting so far. The bar shows how
      often the trained strategy takes each legal action there. Nothing is aggregated, averaged, or hidden
      behind a control.</p>
      <div class="action-legend">
        <span class="legend-item"><span class="swatch fold"></span>Fold</span>
        <span class="legend-item"><span class="swatch call"></span>Check or call</span>
        <span class="legend-item"><span class="swatch raise"></span>Bet or raise</span>
        <span class="legend-item legend-note">Column headings give the betting, who acts, and what is legal there.</span>
      </div>
    </section>

    <section>
      <h2>Trained strategy</h2>
      <div class="algo-tabs" role="tablist">
        <button class="tab-btn is-active" type="button" data-algo="vanilla">CFR</button>
        <button class="tab-btn" type="button" data-algo="cfr_plus">CFR+</button>
        <button class="tab-btn" type="button" data-algo="predictive">Predictive RM+</button>
        <button class="tab-btn" type="button" data-algo="mccfr">MCCFR</button>
      </div>

      <div data-algo-panel="vanilla">{vanilla_plates}</div>
      <div data-algo-panel="cfr_plus" hidden>{cfr_plus_plates}</div>
      <div data-algo-panel="predictive" hidden>{predictive_plates}</div>
      <div data-algo-panel="mccfr" hidden>{mccfr_plates}</div>
    </section>

    <section>
      <h2>Play a hand</h2>
      <p>Against the algorithm selected above. Seats alternate every hand, so you act first in half of
      them. Both players ante 1; a bet costs 2 in round one and 4 in round two, and each round allows a
      bet and one raise.</p>

      <div class="play-algo-switch">
        <span class="play-algo-switch-label">Opponent</span>
        <div class="algo-tabs algo-tabs-compact" role="tablist">
          <button class="tab-btn is-active" type="button" data-algo="vanilla">CFR</button>
          <button class="tab-btn" type="button" data-algo="cfr_plus">CFR+</button>
          <button class="tab-btn" type="button" data-algo="predictive">Predictive RM+</button>
          <button class="tab-btn" type="button" data-algo="mccfr">MCCFR</button>
        </div>
      </div>

      <div class="play-area">
        <div class="seats">
          <div class="seat">
            <span class="seat-label">Bot</span>
            <span class="card is-hidden" id="bot-card">?</span>
          </div>
          <div class="seat board">
            <span class="seat-label">Board</span>
            <span class="card is-hidden" id="board-card">?</span>
          </div>
          <div class="seat">
            <span class="seat-label">You</span>
            <span class="card is-hidden" id="human-card">?</span>
          </div>
        </div>

        <div class="pot-row">
          <span class="pot-item"><span class="pot-label">Pot</span><span class="pot-value" id="pot">0</span></span>
          <span class="pot-item"><span class="pot-label">You put in</span><span class="pot-value" id="you-put-in">0</span></span>
          <span class="pot-item" id="to-call-item" hidden><span class="pot-label">To call</span><span class="pot-value" id="to-call">0</span></span>
        </div>

        <ol class="hand-log" id="log"><li class="log-empty">Deal a hand to start.</li></ol>

        <div class="controls">
          <button class="btn" type="button" id="deal">Deal</button>
          <span class="control-spacer"></span>
          <button class="act-btn act-f" type="button" id="act-f" disabled>Fold</button>
          <button class="act-btn act-c" type="button" id="act-c" disabled>Check</button>
          <button class="act-btn act-r" type="button" id="act-r" disabled>Bet 2</button>
        </div>

        <div class="result-row">
          <span class="result" id="result"></span>
          <span class="chip-total" id="chip-total"><span class="chip-total-label">Running total</span>0</span>
        </div>
      </div>
    </section>

    <section>
      <h2>Checked against the published value</h2>
      <p class="anchor-line">Leduc has no closed-form equilibrium the way Kuhn does, so four algorithms
      agreeing is most of the evidence here. Agreement alone would not be enough, since all four share one
      game module and would agree just as happily on a game with a wrong rule in it. The value below is
      external: {published_value}, the first player's expected winnings under any exact Nash equilibrium,
      solved by linear programming and published by Lanctot et al. in 2017.</p>
      <table class="data-table verify-table">
        <thead>
          <tr><th>Algorithm</th><th>Game value</th><th>Off by</th><th>Exploitability</th><th>Nodes / iteration</th></tr>
        </thead>
        <tbody>{verification_rows}</tbody>
      </table>
      <p>Each gap is smaller than that strategy's own exploitability allows, which is the bound the
      arithmetic guarantees: the equilibrium value and the value of a strategy pair both sit between that
      pair's two best-response values.</p>
    </section>

    <section>
      <h2>Convergence, per node touched</h2>
      <p>The Kuhn page plots exploitability against iterations. That comparison is misleading here. MCCFR
      samples the opponent's actions instead of walking all of them, so it does roughly 36 nodes of work per
      iteration where the other three do 85, and counting iterations hides exactly the difference worth
      seeing. This plots the same exploitability against the work actually done. Each point averages
      {seeds} seeds.</p>
      <div class="chart-panel">
        {convergence_chart}
        <div class="chart-legend">
          <span class="legend-item"><span class="swatch" style="background: {vanilla_color};"></span>CFR</span>
          <span class="legend-item"><span class="swatch" style="background: {cfr_plus_color};"></span>CFR+</span>
          <span class="legend-item"><span class="swatch" style="background: {predictive_color};"></span>Predictive RM+</span>
          <span class="legend-item"><span class="swatch" style="background: {mccfr_color};"></span>MCCFR</span>
        </div>
      </div>
      <div class="callout" style="--co: {mccfr_color}; --co-label: {mccfr_color};">
        <div class="callout-label">Why MCCFR is here and not on the Kuhn page</div>
        <div class="callout-body">On Kuhn poker, external sampling touched more nodes per iteration than
        the full-traversal algorithms, not fewer, so it had no advantage to show and was taken off that
        page. Leduc's tree is large enough for the sampling to pay, which is what this chart was built to
        check. One cost comes with it: sampling can leave an information set unvisited when the strategy
        has learned to avoid the action leading to it, so an MCCFR cell may be showing uniform play rather
        than a trained decision.</div>
      </div>
    </section>

    <section>
      <h2>What changes from Kuhn</h2>
      <p>Kuhn poker is one betting round with one card each. Leduc adds a second round and a public card,
      and that is enough to break two things the Kuhn implementation could take for granted.</p>
      <h3>The players stop alternating</h3>
      <p>Whoever calls to close round one also acts first in round two, so the same player can face two
      decisions in a row. The Kuhn code negated the utility on every step back up the tree, which quietly
      assumes strict alternation. Here every recursion reports utility to the first player, and each
      decision applies its own sign.</p>
      <h3>Actions stop being always legal</h3>
      <p>Both of Kuhn's actions are legal everywhere. In Leduc you cannot fold with no bet in front of you,
      and you cannot raise once the round is capped, so the column headings above vary between two and three
      actions. Each information set's regret is sized to the actions legal there, which is sound because the
      betting is part of the information set: the legal actions cannot change between visits to it.</p>
      <h3>The public card splits the beliefs</h3>
      <p>Measuring exploitability means letting one player respond as well as possible while tracking what
      they could know. In round one the public card is dealt but not shown, so the responder has to pick one
      action against every possibility at once. In round two they can see it and decide per card. Both fall
      out of grouping beliefs by the responder's own information set before choosing.</p>
    </section>

    <section>
      <h2>Sources</h2>
      <ul class="refs">
        <li>
          <span class="ref-title">Heads-up Limit Hold'em Poker is Solved &mdash; Bowling, Burch, Johanson, Tammelin, 2015</span>
          <span class="ref-meta">Source of the game sizes quoted above: 3.19 &times; 10<sup>14</sup>
          decision points for heads-up limit hold'em, against 12 information sets for Kuhn poker.</span>
        </li>
        <li>
          <span class="ref-title">Bayes' Bluff: Opponent Modelling in Poker &mdash; Southey, Bowling, Larson, Piccione, Burch, Billings, Rayner, 2005</span>
          <span class="ref-meta">Where Leduc hold'em is introduced. The rules implemented here match its
          description on every point it states; it does not say what beats what at showdown, and the rule
          used here, that a private card pairing the board beats any unpaired holding, is supported
          indirectly by the game value coming out right.</span>
        </li>
        <li>
          <span class="ref-title">A Unified Game-Theoretic Approach to Multiagent Reinforcement Learning &mdash; Lanctot et al., 2017</span>
          <span class="ref-meta">Source of the published equilibrium value used above, solved by
          sequence-form linear programming.</span>
        </li>
        <li>
          <span class="ref-title">Variance Reduction in Monte Carlo CFR using Baselines &mdash; Schmid, Burch, Lanctot, Moravcik, Kadlec, Bowling, 2018</span>
          <span class="ref-meta">States Leduc's raise cap more precisely than the original does: at most two
          bet or raise actions per round.</span>
        </li>
      </ul>
    </section>
    </main>

    <footer class="site-footer">
      <span class="credit">Trained fresh at startup. Numbers move between runs; the shapes do not.</span>
    </footer>
  </div>

<script>
async function postJSON(url, body) {{
  const res = await fetch(url, {{
    method: "POST",
    headers: {{"Content-Type": "application/json"}},
    body: JSON.stringify(body || {{}}),
  }});
  return res.json();
}}

const ACT = {{f: "act-f", c: "act-c", r: "act-r"}};

function showCard(id, rank) {{
  const el = document.getElementById(id);
  el.textContent = rank === null || rank === undefined ? "?" : rank;
  el.classList.toggle("is-hidden", rank === null || rank === undefined);
}}

function render(state) {{
  showCard("human-card", state.humanCard);
  showCard("board-card", state.boardCard);
  showCard("bot-card", state.terminal ? state.botCard : null);

  document.getElementById("pot").textContent = state.pot;
  document.getElementById("you-put-in").textContent = state.youPutIn;
  document.getElementById("to-call-item").hidden = !state.toCall;
  document.getElementById("to-call").textContent = state.toCall;

  const log = document.getElementById("log");
  log.replaceChildren(...state.log.map((line) => {{
    const li = document.createElement("li");
    li.textContent = line;
    return li;
  }}));
  if (!state.log.length) {{
    const li = document.createElement("li");
    li.className = "log-empty";
    li.textContent = "Waiting for the first action.";
    log.replaceChildren(li);
  }}

  const legal = new Set(state.legalActions);
  for (const [action, id] of Object.entries(ACT)) {{
    const btn = document.getElementById(id);
    btn.disabled = state.terminal || !legal.has(action);
  }}
  document.getElementById("act-c").textContent = state.toCall ? `Call ${{state.toCall}}` : "Check";
  document.getElementById("act-r").textContent = state.toCall
    ? `Raise to ${{state.raiseTo}}`
    : `Bet ${{state.raiseTo}}`;

  const result = document.getElementById("result");
  if (state.terminal) {{
    const won = state.humanPayoff;
    result.className = `result ${{won > 0 ? "up" : won < 0 ? "down" : ""}}`;
    result.textContent = won > 0 ? `You win ${{won}}` : won < 0 ? `You lose ${{-won}}` : "Split";
  }} else {{
    result.className = "result";
    result.textContent = "";
  }}

  renderChipTally(state.runningTotal);
}}

function renderChipTally(total) {{
  const el = document.getElementById("chip-total");
  el.className = `chip-total ${{total > 0 ? "up" : total < 0 ? "down" : ""}}`;
  const label = document.createElement("span");
  label.className = "chip-total-label";
  label.textContent = "Running total";
  el.replaceChildren(label, document.createTextNode(total > 0 ? `+${{total}}` : `${{total}}`));
}}

function resetPlayArea() {{
  ["human-card", "board-card", "bot-card"].forEach((id) => showCard(id, null));
  document.getElementById("pot").textContent = "0";
  document.getElementById("you-put-in").textContent = "0";
  document.getElementById("to-call-item").hidden = true;
  const li = document.createElement("li");
  li.className = "log-empty";
  li.textContent = "Deal a hand to start.";
  document.getElementById("log").replaceChildren(li);
  document.getElementById("result").textContent = "";
  Object.values(ACT).forEach((id) => {{ document.getElementById(id).disabled = true; }});
}}

document.querySelectorAll(".tab-btn").forEach((btn) => {{
  btn.addEventListener("click", async () => {{
    const algo = btn.dataset.algo;
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("is-active", b.dataset.algo === algo));
    document.querySelectorAll("[data-algo-panel]").forEach((el) => {{
      el.hidden = el.dataset.algoPanel !== algo;
    }});
    const state = await postJSON("/api/leduc/select-algorithm", {{algorithm: algo}});
    resetPlayArea();
    renderChipTally(state.runningTotal);
  }});
}});

document.getElementById("deal").addEventListener("click", async () => {{
  render(await postJSON("/api/leduc/new-hand"));
}});
for (const [action, id] of Object.entries(ACT)) {{
  document.getElementById(id).addEventListener("click", async () => {{
    render(await postJSON("/api/leduc/act", {{action}}));
  }});
}}
</script>
</body>
</html>
"""


def make_handler(sessions, pages):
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

            # /api/<game>/<action>, one session per game.
            parts = self.path.strip("/").split("/")
            if len(parts) != 3 or parts[0] != "api" or parts[1] not in sessions:
                self._send_json({"error": "not found"}, status=404)
                return
            session = sessions[parts[1]]

            try:
                if parts[2] == "new-hand":
                    self._send_json(session.new_hand())
                elif parts[2] == "act":
                    action = json.loads(raw)["action"]
                    self._send_json(session.act(action))
                elif parts[2] == "select-algorithm":
                    algorithm = json.loads(raw)["algorithm"]
                    session.set_algorithm(algorithm)
                    self._send_json({
                        "algorithm": session.algorithm,
                        "runningTotal": session.running_totals[session.algorithm],
                    })
                else:
                    self._send_json({"error": "not found"}, status=404)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)

    return Handler



LEDUC_TRAINERS = {
    "vanilla": train_vanilla,
    "cfr_plus": train_cfr_plus,
    "predictive": train_predictive,
    "mccfr": train_mccfr,
}


def build_leduc_page():
    trained = {}
    for algo in LEDUC_ALGORITHMS:
        print(f"Training {ALGO_LABELS[algo]} on Leduc hold'em ({LEDUC_TRAINING_ITERATIONS} iterations)...")
        counter = [0]
        _, strategy = LEDUC_TRAINERS[algo](
            leduc, LEDUC_TRAINING_ITERATIONS, rng=random.Random(), node_counter=counter
        )
        trained[algo] = {
            "strategy": strategy,
            "nodes_per_iteration": counter[0] / LEDUC_TRAINING_ITERATIONS,
        }

    print("Computing Leduc convergence curves (exploitability vs. nodes touched)...")
    series_by_algo = {
        algo: compute_node_series(leduc, LEDUC_TRAINERS[algo], LEDUC_CHECKPOINTS, LEDUC_SEEDS)
        for algo in LEDUC_ALGORITHMS
    }

    plates = {
        algo: render_leduc_plates(trained[algo]["strategy"]) for algo in LEDUC_ALGORITHMS
    }

    page = LEDUC_PAGE_TEMPLATE.format(
        iterations=_format_count(LEDUC_TRAINING_ITERATIONS),
        seeds=len(LEDUC_SEEDS),
        published_value=f"{LEDUC_PUBLISHED_VALUE:.6f}",
        verification_rows=render_verification_rows(trained),
        vanilla_plates=plates["vanilla"],
        cfr_plus_plates=plates["cfr_plus"],
        predictive_plates=plates["predictive"],
        mccfr_plates=plates["mccfr"],
        vanilla_color=ALGO_COLORS["vanilla"],
        cfr_plus_color=ALGO_COLORS["cfr_plus"],
        predictive_color=ALGO_COLORS["predictive"],
        mccfr_color=ALGO_COLORS["mccfr"],
        convergence_chart=render_convergence_chart(
            series_by_algo,
            x_axis_title="Nodes touched (log scale)",
            aria_label="Exploitability versus nodes touched for CFR, CFR+, predictive RM+ and MCCFR on Leduc hold'em",
            x_unit_label="nodes",
        ),
    )
    return page, {algo: trained[algo]["strategy"] for algo in LEDUC_ALGORITHMS}


def main():
    print(f"Training vanilla CFR on Kuhn poker ({TRAINING_ITERATIONS} iterations)...")
    vanilla_value, vanilla_strategy = train_vanilla(kuhn, TRAINING_ITERATIONS, rng=random.Random())

    print(f"Training CFR+ on Kuhn poker ({TRAINING_ITERATIONS} iterations)...")
    cfr_plus_value, cfr_plus_strategy = train_cfr_plus(kuhn, TRAINING_ITERATIONS, rng=random.Random())

    print(f"Training predictive RM+ on Kuhn poker ({TRAINING_ITERATIONS} iterations)...")
    predictive_value, predictive_strategy = train_predictive(kuhn, TRAINING_ITERATIONS, rng=random.Random())

    print("Computing convergence curves (exploitability vs. iterations, averaged across seeds)...")
    series_by_algo = {
        "vanilla": compute_convergence_series(kuhn, train_vanilla, CONVERGENCE_CHECKPOINTS, CONVERGENCE_SEEDS),
        "cfr_plus": compute_convergence_series(kuhn, train_cfr_plus, CONVERGENCE_CHECKPOINTS, CONVERGENCE_SEEDS),
        "predictive": compute_convergence_series(kuhn, train_predictive, CONVERGENCE_CHECKPOINTS, CONVERGENCE_SEEDS),
    }

    kuhn_page_html = KUHN_PAGE_TEMPLATE.format(
        vanilla_iterations=TRAINING_ITERATIONS,
        vanilla_avg_value=vanilla_value,
        vanilla_tiers=render_strategy_tiers(vanilla_strategy, alpha_labels=alpha_labels_for(vanilla_strategy)),
        cfr_plus_iterations=TRAINING_ITERATIONS,
        cfr_plus_avg_value=cfr_plus_value,
        cfr_plus_tiers=render_strategy_tiers(cfr_plus_strategy, alpha_labels=alpha_labels_for(cfr_plus_strategy)),
        predictive_iterations=TRAINING_ITERATIONS,
        predictive_avg_value=predictive_value,
        predictive_tiers=render_strategy_tiers(predictive_strategy, alpha_labels=alpha_labels_for(predictive_strategy)),
        equilibrium_tiers=render_strategy_tiers(
            EQUILIBRIUM_STRATEGY,
            first_to_act_note="Every alpha from 0 to 1/3 is an equally good "
            "equilibrium strategy, this tab just picks one.",
            alpha_labels=alpha_labels_for(EQUILIBRIUM_STRATEGY),
        ),
        convergence_seeds=len(CONVERGENCE_SEEDS),
        vanilla_color=ALGO_COLORS["vanilla"],
        cfr_plus_color=ALGO_COLORS["cfr_plus"],
        predictive_color=ALGO_COLORS["predictive"],
        convergence_chart=render_convergence_chart(
            series_by_algo,
            x_axis_title="Iterations (log scale)",
            aria_label="Exploitability versus training iterations for CFR, CFR+, and predictive RM+",
            x_unit_label="iterations",
        ),
    )
    leduc_page_html, leduc_strategies = build_leduc_page()

    pages = {
        "/": HOME_PAGE_HTML,
        "/pages/kuhn-poker": kuhn_page_html,
        "/pages/leduc-holdem": leduc_page_html,
    }
    algorithms = {
        "vanilla": vanilla_strategy,
        "cfr_plus": cfr_plus_strategy,
        "predictive": predictive_strategy,
        "equilibrium": EQUILIBRIUM_STRATEGY,
    }
    sessions = {
        "kuhn": KuhnSession(algorithms, random.Random()),
        "leduc": LeducSession(leduc_strategies, random.Random()),
    }

    server = ThreadingHTTPServer(("localhost", PORT), make_handler(sessions, pages))
    print(f"Serving on http://localhost:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
