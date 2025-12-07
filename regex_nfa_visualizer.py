import streamlit as st
import graphviz
import os

# If PATH ever breaks again, uncomment and set your Graphviz bin path:
# os.environ["PATH"] += os.pathsep + r"C:\Users\sara\Downloads\windows_10_cmake_Release_Graphviz-14.0.5-win64\Graphviz-14.0.5-win64\bin"

st.set_page_config(page_title="Regex → NFA Visualizer", layout="wide")

st.markdown(
    """
    <style>
    h1, h2, h3 {
        font-family: "Segoe UI", system-ui, sans-serif;
        color: #111827 !important;
    }
    .stTabs [data-baseweb="tab"] {
        font-family: "Segoe UI", system-ui, sans-serif;
        color: #4b5563;
    }
    .stTabs [data-baseweb="tab"][aria-selected="true"] {
        color: #2563eb;
        border-bottom: 2px solid #2563eb;
        font-weight: 600;
    }
    .stTextInput>div>div>input {
        border-radius: 6px;
    }
    .stButton>button {
        background-color: #2563eb;
        color: white;
        border-radius: 6px;
        border: none;
    }
    .stButton>button:hover {
        background-color: #1d4ed8;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ----------------- NFA data structures -----------------

class NFAState:
    def __init__(self, state_id):
        self.id = state_id
        self.transitions = {}  # symbol (str or None for ε) -> set[NFAState]
        self.is_final = False

class NFA:
    def __init__(self, start_state, final_states):
        self.start = start_state
        self.final_states = final_states  # set[NFAState]
        self.states = set()

def register_states(nfa, *states):
    for s in states:
        if isinstance(s, NFAState):
            nfa.states.add(s)

# ----------------- Regex helpers -----------------[web:82][web:87]

def add_concatenation_symbols(regex: str) -> str:
    """Insert '.' for explicit concatenation in a regex."""
    result = []
    prev = ""
    for c in regex:
        if prev:
            if (
                (prev.isalnum() or prev in ')*+?')
                and
                (c.isalnum() or c == '(')
            ):
                result.append('.')
        result.append(c)
        prev = c
    return ''.join(result)

def shunting_yard(regex):
    """Infix regex -> postfix using shunting-yard."""
    precedence = {'*': 3, '.': 2, '|': 1, '+': 3, '?': 3}
    stack = []
    output = []
    i = 0

    while i < len(regex):
        c = regex[i]
        if c.isalnum():
            output.append(c)
        elif c in precedence:
            while stack and stack[-1] != '(' and precedence.get(stack[-1], 0) >= precedence[c]:
                output.append(stack.pop())
            stack.append(c)
        elif c == '(':
            stack.append(c)
        elif c == ')':
            while stack and stack[-1] != '(':
                output.append(stack.pop())
            if stack and stack[-1] == '(':
                stack.pop()
        elif c == '\\':  # escaped literal
            i += 1
            if i < len(regex):
                output.append(regex[i])
        i += 1

    while stack:
        output.append(stack.pop())
    return ''.join(output)

# ----------------- Thompson construction: postfix -> NFA -----------------[web:16][web:73]

def thompson_construct(postfix):
    state_counter = 0
    stack = []

    def create_state():
        nonlocal state_counter
        s = NFAState(state_counter)
        state_counter += 1
        return s

    for symbol in postfix:
        if symbol.isalnum():
            start = create_state()
            accept = create_state()
            accept.is_final = True
            start.transitions.setdefault(symbol, set()).add(accept)
            nfa = NFA(start, {accept})
            register_states(nfa, start, accept)
            stack.append(nfa)

        elif symbol == '|':
            nfa2 = stack.pop()
            nfa1 = stack.pop()
            start = create_state()
            accept = create_state()
            accept.is_final = True

            start.transitions.setdefault(None, set()).update({nfa1.start, nfa2.start})
            for f in nfa1.final_states:
                f.is_final = False
                f.transitions.setdefault(None, set()).add(accept)
            for f in nfa2.final_states:
                f.is_final = False
                f.transitions.setdefault(None, set()).add(accept)

            nfa = NFA(start, {accept})
            nfa.states.update(nfa1.states | nfa2.states)
            register_states(nfa, start, accept)
            stack.append(nfa)

        elif symbol == '.':  # concatenation
            nfa2 = stack.pop()
            nfa1 = stack.pop()
            for f in nfa1.final_states:
                f.is_final = False
                f.transitions.setdefault(None, set()).add(nfa2.start)
            nfa = NFA(nfa1.start, nfa2.final_states)
            nfa.states.update(nfa1.states | nfa2.states)
            stack.append(nfa)

        elif symbol == '*':
            nfa1 = stack.pop()
            start = create_state()
            accept = create_state()
            accept.is_final = True

            start.transitions.setdefault(None, set()).update({nfa1.start, accept})
            for f in nfa1.final_states:
                f.is_final = False
                f.transitions.setdefault(None, set()).update({nfa1.start, accept})

            nfa = NFA(start, {accept})
            nfa.states.update(nfa1.states)
            register_states(nfa, start, accept)
            stack.append(nfa)

        elif symbol == '+':
            nfa1 = stack.pop()
            start = create_state()
            accept = create_state()
            accept.is_final = True

            start.transitions.setdefault(None, set()).add(nfa1.start)
            for f in nfa1.final_states:
                f.is_final = False
                f.transitions.setdefault(None, set()).update({nfa1.start, accept})

            nfa = NFA(start, {accept})
            nfa.states.update(nfa1.states)
            register_states(nfa, start, accept)
            stack.append(nfa)

        elif symbol == '?':
            nfa1 = stack.pop()
            start = create_state()
            accept = create_state()
            accept.is_final = True

            start.transitions.setdefault(None, set()).update({nfa1.start, accept})
            for f in nfa1.final_states:
                f.is_final = False
                f.transitions.setdefault(None, set()).add(accept)

            nfa = NFA(start, {accept})
            nfa.states.update(nfa1.states)
            register_states(nfa, start, accept)
            stack.append(nfa)

    return stack[0]

# ----------------- ASCII visualization -----------------[web:74][web:87]

def visualize_nfa_ascii(nfa):
    lines = []
    lines.append("NFA (S = start, F = final, ε = epsilon)")
    desc = []
    for s in sorted(nfa.states, key=lambda x: x.id):
        tag = ""
        if s is nfa.start:
            tag += "S"
        if s.is_final:
            tag += "F"
        desc.append(f"{s.id}({tag})" if tag else str(s.id))
    lines.append("States: " + ", ".join(desc))

    lines.append("Transitions:")
    for s in sorted(nfa.states, key=lambda x: x.id):
        for sym, targets in s.transitions.items():
            label = "ε" if sym is None else sym
            tgt = ", ".join(str(t.id) for t in sorted(targets, key=lambda x: x.id))
            lines.append(f"  {s.id} --{label}--> {tgt}")

    finals = ", ".join(str(s.id) for s in sorted(nfa.final_states, key=lambda x: x.id))
    lines.append(f"Start state: {nfa.start.id}")
    lines.append(f"Final states: {finals}")
    return "\n".join(lines)

# ----------------- NFA simulation -----------------[web:16][web:74]

def epsilon_closure(states):
    stack = list(states)
    closure = set(states)
    while stack:
        s = stack.pop()
        if None in s.transitions:
            for t in s.transitions[None]:
                if t not in closure:
                    closure.add(t)
                    stack.append(t)
    return closure

def move(states, symbol):
    nxt = set()
    for s in states:
        if symbol in s.transitions:
            nxt.update(s.transitions[symbol])
    return nxt

def simulate_nfa(nfa, input_string):
    steps = []
    current = epsilon_closure({nfa.start})
    steps.append(f"Start: {sorted(s.id for s in current)}")
    for ch in input_string:
        current = epsilon_closure(move(current, ch))
        steps.append(f"After '{ch}': {sorted(s.id for s in current)}")
    accepts = any(s in nfa.final_states for s in current)
    steps.append("Result: " + ("MATCH ✅" if accepts else "NO MATCH ❌"))
    return accepts, "\n".join(steps)

# ----------------- Graphviz diagram (small, sharp, fits) -----------------[web:75][web:79][web:90]

def visualize_nfa_graph(nfa):
    dot = graphviz.Digraph(engine="dot", format="png")
    dot.attr(rankdir="LR")
    dot.attr(size="4,2")          # small box
    dot.attr(ratio="compress")    # scale automaton to fit box
    dot.attr('graph', dpi="160", bgcolor="white")

    dot.attr('node', fontsize='10', width="0.25", height="0.25",
             style="filled", fillcolor="lightblue", fontcolor="black")
    dot.attr('edge', fontsize='9', color="black", fontcolor="black")

    for s in nfa.states:
        shape = "doublecircle" if s.is_final else "circle"
        dot.node(str(s.id), shape=shape)

    dot.node("start", shape="point", fillcolor="black", style="filled")
    dot.edge("start", str(nfa.start.id), color="black")

    for s in nfa.states:
        for sym, targets in s.transitions.items():
            label = "ε" if sym is None else sym
            for t in targets:
                dot.edge(str(s.id), str(t.id), label=label)

    return dot

# ----------------- Streamlit UI -----------------

st.title("⚙️ Regex → NFA Visualizer")

regex = st.text_input("Enter regular expression", value="a(b|c)*")

if st.button("Convert to NFA"):
    try:
        explicit = add_concatenation_symbols(regex)
        postfix = shunting_yard(explicit)
        nfa = thompson_construct(postfix)
        st.session_state["postfix"] = postfix
        st.session_state["nfa"] = nfa
    except Exception as e:
        st.error(f"Error while building NFA: {e}")
        st.stop()

tab1, tab2, tab3 = st.tabs(["Postfix & ASCII", "NFA Diagram", "Simulation"])

with tab1:
    if "nfa" in st.session_state:
        st.subheader("Postfix notation")
        st.code(st.session_state["postfix"], language="text")
        st.subheader("ASCII NFA")
        st.code(visualize_nfa_ascii(st.session_state["nfa"]), language="text")
    else:
        st.info("Click **Convert to NFA** to generate the automaton.")

with tab2:
    if "nfa" in st.session_state:
        nfa = st.session_state["nfa"]
        if not nfa.states:
            st.error("NFA has no recorded states; something went wrong in construction.")
        else:
            st.subheader("Graphviz transition diagram")
            dot = visualize_nfa_graph(nfa)
            png = dot.pipe(format="png")
            # small, sharp image; no stretching, so whole NFA is visible
            st.image(png, caption="NFA diagram (scaled to fit)", use_container_width=False)
    else:
        st.info("Build an NFA first to see the diagram.")

with tab3:
    if "nfa" in st.session_state:
        st.subheader("Test a string")
        test_str = st.text_input("Input string", value="abc", key="test_str")
        if st.button("Run simulation"):
            accepts, trace = simulate_nfa(st.session_state["nfa"], test_str)
            st.code(trace, language="text")
    else:
        st.info("Build an NFA first to run simulations.")
