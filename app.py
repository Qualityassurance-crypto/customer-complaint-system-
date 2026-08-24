"""
app.py
------
Main Streamlit entry point for the Customer Complaint Management System.
Handles authentication (simple username/password with roles) and renders
the sidebar navigation, delegating each page's content to pages/*.py.

Run with:
    streamlit run app.py
"""

from __future__ import annotations

import streamlit as st

import config
import crud
from database import init_db
from utils import setup_logging, verify_password

# --------------------------------------------------------------------------
# Page config (must be first Streamlit call)
# --------------------------------------------------------------------------
st.set_page_config(
    page_title=config.APP_TITLE,
    page_icon=config.APP_ICON,
    layout="wide",
    initial_sidebar_state="expanded",
)

setup_logging()
init_db()  # idempotent — creates tables/seeds defaults only if missing

# --------------------------------------------------------------------------
# Global style
# --------------------------------------------------------------------------
st.markdown(
    """
    <style>
    .block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
    [data-testid="stMetric"] {
        background-color: #F8F9FB;
        border: 1px solid #E6E9EF;
        border-radius: 10px;
        padding: 14px 16px 8px 16px;
    }
    [data-testid="stMetricLabel"] { font-weight: 600; color: #444; }
    .status-badge {
        display: inline-block; padding: 3px 10px; border-radius: 12px;
        color: white; font-size: 0.80rem; font-weight: 600;
    }
    section[data-testid="stSidebar"] { border-right: 1px solid #E6E9EF; }
    </style>
    """,
    unsafe_allow_html=True,
)


# --------------------------------------------------------------------------
# Authentication
# --------------------------------------------------------------------------
def login_screen() -> None:
    st.markdown(f"## {config.APP_ICON} {config.APP_TITLE}")
    st.caption(config.COMPANY_NAME)
    st.divider()

    _, col, _ = st.columns([1, 1.2, 1])
    with col:
        with st.form("login_form", border=True):
            st.markdown("#### Sign in")
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", use_container_width=True, type="primary")

            if submitted:
                user = crud.get_user(username.strip())
                if user and user["active"] and verify_password(password, user["password_hash"]):
                    st.session_state["auth_user"] = {
                        "username": user["username"],
                        "full_name": user["full_name"],
                        "role": user["role"],
                    }
                    st.rerun()
                else:
                    st.error("Invalid username or password, or the account is inactive.")

        with st.expander("First time here?"):
            st.write(
                f"A default administrator account is created automatically:\n\n"
                f"- **Username:** `{config.DEFAULT_ADMIN_USERNAME}`\n"
                f"- **Password:** `{config.DEFAULT_ADMIN_PASSWORD}`\n\n"
                "Please change this password immediately after logging in "
                "(Settings → Users)."
            )


def logout() -> None:
    st.session_state.pop("auth_user", None)
    st.rerun()


def has_permission(action: str) -> bool:
    user = st.session_state.get("auth_user")
    if not user:
        return False
    return user["role"] in config.PERMISSIONS.get(action, [])


# --------------------------------------------------------------------------
# Navigation
# --------------------------------------------------------------------------
NAV_ITEMS = [
    ("📊 Dashboard", "dashboard"),
    ("📝 New Complaint", "new_complaint"),
    ("📋 Complaint Register", "complaint_register"),
    ("🔍 Investigation & CAPA", "investigation"),
    ("📈 Analytics", "analytics"),
    ("🧾 Reports", "reports"),
    ("📥 Import Historical Data", "import_data"),
    ("🗄️ Database Management", "database_management"),
    ("⚙️ Settings", "settings"),
]


def main() -> None:
    if "auth_user" not in st.session_state:
        login_screen()
        return

    user = st.session_state["auth_user"]

    with st.sidebar:
        st.markdown(f"### {config.APP_ICON} {config.APP_TITLE}")
        st.caption(config.COMPANY_NAME)
        st.divider()
        st.markdown(f"**{user['full_name'] or user['username']}**")
        st.caption(f"Role: {user['role']}")
        if st.button("Logout", use_container_width=True):
            logout()
        st.divider()

        labels = [item[0] for item in NAV_ITEMS]
        keys = [item[1] for item in NAV_ITEMS]
        if "nav_choice" not in st.session_state:
            st.session_state["nav_choice"] = labels[0]
        choice_label = st.radio("Navigation", labels, label_visibility="collapsed",
                                 key="nav_choice")
        page_key = keys[labels.index(choice_label)]

    # Route to the selected page module.
    if page_key == "dashboard":
        from pages import dashboard
        dashboard.render(user)
    elif page_key == "new_complaint":
        from pages import new_complaint
        if has_permission("add_complaint"):
            new_complaint.render(user)
        else:
            st.error("You do not have permission to add complaints.")
    elif page_key == "complaint_register":
        from pages import complaint_register
        complaint_register.render(user)
    elif page_key == "investigation":
        from pages import investigation
        investigation.render(user)
    elif page_key == "analytics":
        from pages import analytics as analytics_page
        analytics_page.render(user)
    elif page_key == "reports":
        from pages import reports as reports_page
        reports_page.render(user)
    elif page_key == "import_data":
        from pages import import_data
        if has_permission("import_data"):
            import_data.render(user)
        else:
            st.error("You do not have permission to import data.")
    elif page_key == "database_management":
        from pages import database_management
        if has_permission("database_management"):
            database_management.render(user)
        else:
            st.error("You do not have permission to access database management.")
    elif page_key == "settings":
        from pages import settings as settings_page
        if has_permission("manage_settings"):
            settings_page.render(user)
        else:
            st.error("You do not have permission to access settings.")


if __name__ == "__main__":
    main()
