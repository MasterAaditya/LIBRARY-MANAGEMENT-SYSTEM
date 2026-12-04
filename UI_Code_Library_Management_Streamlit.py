import html
import json
import random
import string
from datetime import datetime
from pathlib import Path

import streamlit as st

DATABASE = Path("Library.json")


# ---------- Data layer (same JSON format as the terminal version) ----------

def load_data():
    if DATABASE.exists():
        content = DATABASE.read_text(encoding="utf-8").strip()
        if content:
            return json.loads(content)
    return {"books": [], "members": []}


def save_data(data):
    DATABASE.write_text(json.dumps(data, indent=4, default=str), encoding="utf-8")


def gen_id(prefix, items):
    used = {item["id"] for item in items}
    while True:
        new_id = prefix + "-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
        if new_id not in used:
            return new_id


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def add_book(data, title, author, copies):
    data["books"].append({
        "id": gen_id("B", data["books"]),
        "title": title,
        "author": author,
        "total_copies": copies,
        "available_copies": copies,
        "added_on": now(),
    })
    save_data(data)


def add_member(data, name, email):
    # "borowed" keeps the original spelling so your existing Library.json still works
    data["members"].append({
        "id": gen_id("M", data["members"]),
        "name": name,
        "email": email,
        "borowed": [],
    })
    save_data(data)


def borrow_book(data, member, book):
    if book["available_copies"] <= 0:
        return False
    member["borowed"].append({"book_id": book["id"], "title": book["title"], "borrow_on": now()})
    book["available_copies"] -= 1
    save_data(data)
    return True


def return_book(data, member, index):
    selected = member["borowed"].pop(index)
    for book in data["books"]:
        if book["id"] == selected["book_id"]:
            book["available_copies"] += 1
            break
    save_data(data)


# ---------- UI ----------

STYLE = """
<style>
.block-container {max-width: 1050px; padding-top: 3.5rem;}
.hero {background: linear-gradient(120deg, #1e1b4b, #4338ca 55%, #7c3aed);
       border-radius: 22px; padding: 3.2rem 2rem; text-align: center; margin: 1rem 0 1.5rem;}
.hero h1 {color: #fff; font-size: clamp(1.7rem, 4vw, 2.7rem); margin: 0;}
.hero p {color: #e0e7ff; font-size: 1.1rem; margin: .8rem 0 0;}
.card {background: #fff; border: 1px solid #e5e7eb; border-top: 5px solid #6366f1;
       border-radius: 16px; padding: 1.2rem; text-align: center; margin-bottom: 1rem;
       box-shadow: 0 6px 18px rgba(30, 27, 75, .08);}
.card .icon {font-size: 1.8rem;}
.card .num {color: #1e1b4b; font-size: 2rem; font-weight: 700;}
.card .label {color: #6b7280;}
.stTabs [data-baseweb="tab"] {font-size: 1.05rem; padding: 0 1rem;}
</style>
"""


def card(column, icon, number, label):
    column.markdown(
        f'<div class="card"><div class="icon">{icon}</div>'
        f'<div class="num">{number}</div><div class="label">{html.escape(label)}</div></div>',
        unsafe_allow_html=True,
    )


def done(message):
    """Remember a success message, then refresh so every tab shows new data."""
    st.session_state["flash"] = message
    st.rerun()


def home_tab(data):
    st.markdown(
        '<div class="hero"><h1>📚 Welcome to the Library Management System</h1>'
        "<p>Manage your books, members and borrowing in one place.</p></div>",
        unsafe_allow_html=True,
    )
    books = data["books"]
    total = sum(b["total_copies"] for b in books)
    available = sum(b["available_copies"] for b in books)

    c1, c2, c3, c4 = st.columns(4)
    card(c1, "📖", len(books), "Book titles")
    card(c2, "👥", len(data["members"]), "Members")
    card(c3, "✅", available, "Copies available")
    card(c4, "🔄", total - available, "Copies borrowed")

    st.subheader("Recently added books")
    if not books:
        st.info("No books yet. Open the Books tab to add your first one.")
    else:
        st.dataframe(
            [{"Title": b["title"], "Author": b["author"], "Added on": b["added_on"]}
             for b in reversed(books[-5:])],
            use_container_width=True, hide_index=True,
        )


def books_tab(data):
    with st.expander("➕ Add a new book", expanded=not data["books"]):
        with st.form("add_book", clear_on_submit=True):
            title = st.text_input("Book title")
            author = st.text_input("Author")
            copies = st.number_input("Copies", min_value=1, value=1, step=1)
            if st.form_submit_button("Add book", type="primary"):
                if title.strip() and author.strip():
                    add_book(data, title.strip(), author.strip(), int(copies))
                    done(f"Book '{title.strip()}' added.")
                else:
                    st.error("Please enter both a title and an author.")

    query = st.text_input("🔍 Search by title or author").strip().lower()
    rows = [
        {"ID": b["id"], "Title": b["title"], "Author": b["author"],
         "Available": b["available_copies"], "Total": b["total_copies"]}
        for b in data["books"]
        if query in b["title"].lower() or query in b["author"].lower()
    ]
    if rows:
        st.dataframe(rows, use_container_width=True, hide_index=True)
    else:
        st.info("No books found.")


def members_tab(data):
    with st.expander("➕ Add a new member", expanded=not data["members"]):
        with st.form("add_member", clear_on_submit=True):
            name = st.text_input("Name")
            email = st.text_input("Email")
            if st.form_submit_button("Add member", type="primary"):
                if name.strip() and "@" in email:
                    add_member(data, name.strip(), email.strip())
                    done(f"Member '{name.strip()}' added.")
                else:
                    st.error("Please enter a name and a valid email.")

    if not data["members"]:
        st.info("There are no members yet.")
        return
    st.dataframe(
        [{"ID": m["id"], "Name": m["name"], "Email": m["email"],
          "Borrowed books": ", ".join(b["title"] for b in m["borowed"]) or "None"}
         for m in data["members"]],
        use_container_width=True, hide_index=True,
    )


def borrow_tab(data):
    st.subheader("Borrow a book")
    available = [b for b in data["books"] if b["available_copies"] > 0]
    if not data["members"]:
        st.info("Add a member first.")
        return
    if not available:
        st.info("No copies are available to borrow right now.")
        return

    member = st.selectbox("Member", data["members"],
                          format_func=lambda m: f"{m['name']} ({m['id']})", key="borrow_member")
    book = st.selectbox("Book", available,
                        format_func=lambda b: f"{b['title']} by {b['author']} ({b['id']})")
    if st.button("Borrow book", type="primary"):
        if borrow_book(data, member, book):
            done(f"{member['name']} borrowed '{book['title']}'.")
        st.error("Sorry, no copies are left.")


def return_tab(data):
    st.subheader("Return a book")
    borrowers = [m for m in data["members"] if m["borowed"]]
    if not borrowers:
        st.info("No borrowed books.")
        return

    member = st.selectbox("Member", borrowers,
                          format_func=lambda m: f"{m['name']} ({m['id']})", key="return_member")
    index = st.selectbox(
        "Book to return", range(len(member["borowed"])),
        format_func=lambda i: f"{member['borowed'][i]['title']} (borrowed {member['borowed'][i]['borrow_on']})",
        key=f"return_book_{member['id']}",
    )
    if st.button("Return book", type="primary"):
        title = member["borowed"][index]["title"]
        return_book(data, member, index)
        done(f"'{title}' returned.")


def main():
    st.set_page_config(page_title="Library Management System", page_icon="📚", layout="wide")
    st.markdown(STYLE, unsafe_allow_html=True)

    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))

    data = load_data()
    home, books, members, borrow, give_back = st.tabs(
        ["🏠 Home", "📖 Books", "👥 Members", "📤 Borrow", "📥 Return"])
    with home:
        home_tab(data)
    with books:
        books_tab(data)
    with members:
        members_tab(data)
    with borrow:
        borrow_tab(data)
    with give_back:
        return_tab(data)


if __name__ == "__main__":
    main()