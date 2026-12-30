"""매니저 전용 일정 등록 및 목록 화면."""

from datetime import date, time, timedelta

import api_client
import streamlit as st

token = st.session_state.get("access_token")
member = st.session_state.get("member") or {}
if not token or member.get("role") != "manager":
    st.error("매니저로 로그인해야 사용할 수 있어요.")
    st.stop()

st.title("📅 매니저 일정 관리")
st.caption("새 일정을 등록하고 아이돌의 전체 일정을 확인합니다.")

try:
    idols = api_client.idols()
except api_client.ApiError as exc:
    st.error(exc.detail)
    st.stop()

if not idols:
    st.info("등록할 아이돌이 없어요.")
    st.stop()

options = {item["idol_number"]: item["name"] for item in idols}
with st.form("schedule_form"):
    idol_number = st.selectbox("아이돌", list(options), format_func=lambda value: options[value])
    title = st.text_input("일정 이름", placeholder="라이브 방송")
    day = st.date_input("날짜", value=date.today() + timedelta(days=1), min_value=date.today())
    starts = st.time_input("시작 시각", value=time(19, 0))
    submitted = st.form_submit_button("일정 등록")

if submitted:
    starts_at = f"{day.isoformat()}T{starts.strftime('%H:%M')}"
    try:
        api_client.create_schedule(token, idol_number, title, starts_at)
        st.success("일정을 등록했어요.")
    except api_client.ApiError as exc:
        if exc.status_code == 401:
            st.error("로그인이 만료됐어요. 다시 로그인해 주세요.")
        elif exc.status_code == 403:
            st.error("매니저 권한이 필요해요.")
        elif exc.status_code == 404:
            st.error("아이돌 정보를 찾을 수 없어요.")
        elif exc.status_code == 409:
            st.error("같은 아이돌의 같은 시각에 일정이 이미 있어요.")
        elif exc.status_code == 422:
            st.error("일정 이름이나 날짜와 시각을 확인해 주세요.")
        else:
            st.error(exc.detail)

st.subheader("등록된 일정")
try:
    rows = api_client.schedules()
    if rows:
        st.dataframe(
            [
                {
                    "아이돌": options.get(row["idol_number"], str(row["idol_number"])),
                    "일정": row["title"],
                    "시각": row["starts_at"].replace("T", " "),
                }
                for row in rows
            ],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("등록된 일정이 없어요.")
except api_client.ApiError as exc:
    st.error(exc.detail)
