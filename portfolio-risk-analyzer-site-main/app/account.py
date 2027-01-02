"""Optional sign-in and saved portfolios (Supabase). Hidden until secrets are set."""
import streamlit as st

def _secrets():
    try:
        return st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"]
    except Exception:
        return None

def _client():
    # one client per visitor, so logins are never shared between sessions
    if "sb" not in st.session_state:
        from supabase import create_client
        st.session_state.sb = create_client(*_secrets())
    return st.session_state.sb

def load(rows):
    st.session_state.holdings = rows
    st.session_state.ver = st.session_state.get("ver", 0) + 1
    st.rerun()

def panel(current):
    if not _secrets():
        return
    st.divider()
    st.subheader("My account")
    try:
        sb = _client()
        if "email" not in st.session_state:
            email = st.text_input("Email")
            pw = st.text_input("Password (6+ characters)", type="password")
            a, b = st.columns(2)
            login, signup = a.button("Log in"), b.button("Sign up")
            st.caption("We store your email and saved portfolios only.")
            if login or signup:
                creds = {"email": email, "password": pw}
                res = sb.auth.sign_up(creds) if signup else sb.auth.sign_in_with_password(creds)
                if res.session:
                    st.session_state.email = email
                    st.rerun()
                st.info("Check your email to confirm, then log in.")
            return
        st.caption("Signed in as " + st.session_state.email)
        name = st.text_input("Portfolio name", "My portfolio")
        if st.button("Save portfolio"):
            sb.table("portfolios").upsert({"name": name, "holdings": current},
                                          on_conflict="user_id,name").execute()
            st.success("Saved")
        saved = {r["name"]: r["holdings"] for r in sb.table("portfolios").select("*").execute().data}
        if saved:
            pick = st.selectbox("Saved portfolios", list(saved))
            a, b = st.columns(2)
            if a.button("Open"):
                load(saved[pick])
            if b.button("Delete"):
                sb.table("portfolios").delete().eq("name", pick).execute()
                st.rerun()
        if st.button("Log out"):
            sb.auth.sign_out()
            del st.session_state["email"], st.session_state["sb"]
            st.rerun()
    except Exception as e:
        st.error(f"Account error: {e}")
