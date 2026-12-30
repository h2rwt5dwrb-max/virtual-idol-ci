"""로그인 상태에 맞춰 팬·매니저 화면을 여는 Streamlit 앱."""

import api_client
import streamlit as st

st.set_page_config(page_title="지민과 함께", page_icon="🎤", layout="wide")

st.session_state.setdefault("access_token", None)
st.session_state.setdefault("member", None)


def logout() -> None:
    """화면의 로그인 정보와 회원별 임시 선택값을 지웁니다."""
    for key in ("access_token", "member", "selected_idol"):
        st.session_state.pop(key, None)
    st.rerun()


token = st.session_state.get("access_token")
member = None
if token:
    try:
        member = api_client.me(token)
        st.session_state.member = member
    except api_client.ApiError as exc:
        if exc.status_code == 401:
            logout()
        st.error(exc.detail)
        st.stop()

if member is None:
    pages = [st.Page("login.py", title="로그인 / 가입", icon="🔐", default=True)]
else:
    pages = [st.Page("fan.py", title="팬 페이지", icon="🎤", default=True)]
    if member.get("role") == "manager":
        pages.append(st.Page("manager.py", title="매니저 페이지", icon="📅"))
    with st.sidebar:
        st.caption(f"{member.get('nickname', '회원')} 님 · {'매니저' if member.get('role') == 'manager' else '팬'}")
        st.button("로그아웃", on_click=logout, width="stretch")

st.navigation(pages).run()
