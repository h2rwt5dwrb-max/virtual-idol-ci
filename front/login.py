"""가입과 로그인 화면."""

import api_client
import streamlit as st

st.title("🎤 지민과 함께")
st.write("노래와 이야기를 나누는 편안한 공간이에요.")

login_tab, signup_tab = st.tabs(["로그인", "회원 가입"])

with login_tab:
    with st.form("login_form"):
        username = st.text_input("아이디", key="login_username")
        password = st.text_input("비밀번호", type="password", key="login_password")
        submitted = st.form_submit_button("로그인", width="stretch")
    if submitted:
        try:
            result = api_client.login(username, password)
            st.session_state.access_token = result["access_token"]
            st.session_state.pop("member", None)
            st.rerun()
        except api_client.ApiError as exc:
            if exc.status_code == 401:
                st.error("아이디나 비밀번호를 확인해 주세요.")
            elif exc.status_code == 422:
                st.error("아이디와 비밀번호를 입력해 주세요.")
            else:
                st.error(exc.detail)

with signup_tab:
    with st.form("signup_form"):
        new_username = st.text_input("아이디", key="signup_username")
        new_password = st.text_input("비밀번호", type="password", key="signup_password")
        nickname = st.text_input("화면에 표시할 이름", key="signup_nickname")
        submitted = st.form_submit_button("가입하기", width="stretch")
    if submitted:
        try:
            api_client.signup(new_username, new_password, nickname)
            st.success("가입했어요. 로그인해 주세요.")
        except api_client.ApiError as exc:
            if exc.status_code == 409:
                st.error("이미 사용 중인 아이디예요.")
            elif exc.status_code == 422:
                st.error("아이디, 비밀번호, 표시할 이름을 확인해 주세요.")
            else:
                st.error(exc.detail)
