"""아이돌 프로필, 대화, 일정, 내 메모를 보여 주는 팬 화면."""

import api_client
import streamlit as st

st.markdown(
    """
<style>
  .fan-hero { padding: 1.1rem 1.35rem; border-radius: 1rem;
    background: linear-gradient(120deg, #f5f0fa, #eef7f8); margin-bottom: 1rem; }
  .fan-hero h1 { color: #51466d; margin: 0; }
  .fan-hero p { color: #696477; margin: .35rem 0 0; }
</style>
""",
    unsafe_allow_html=True,
)

token = st.session_state.get("access_token")
if not token:
    st.info("로그인해 주세요.")
    st.stop()

try:
    idols = api_client.idols()
except api_client.ApiError as exc:
    st.error(exc.detail)
    st.stop()

if not idols:
    st.info("아직 선택할 수 있는 아이돌이 없어요.")
    st.stop()

st.markdown(
    '<div class="fan-hero"><h1>오늘도 편하게 함께하자</h1><p>지민과 노래와 이야기를 나눠요.</p></div>',
    unsafe_allow_html=True,
)
idol_numbers = [item["idol_number"] for item in idols]
chosen_number = st.selectbox(
    "함께할 아이돌",
    idol_numbers,
    format_func=lambda number: next(item["name"] for item in idols if item["idol_number"] == number),
    key="selected_idol",
)

try:
    profile = api_client.idol(chosen_number)
    schedule_rows = api_client.schedules(idol_number=chosen_number)
    memory_rows = api_client.memories(token)
except api_client.ApiError as exc:
    st.error(exc.detail)
    st.stop()

main_column, side_column = st.columns([2.2, 1], gap="large")
with side_column:
    st.subheader(profile["name"])
    photo = api_client.asset_url(profile.get("image_url"))
    if photo:
        st.image(photo, width="stretch")
    st.write(profile.get("personality", ""))
    st.caption(profile.get("catchphrase", ""))

    with st.expander("다가오는 일정", expanded=True):
        if schedule_rows:
            for item in schedule_rows:
                st.write(f"**{item['title']}**  \n{item['starts_at'].replace('T', ' ')}")
        else:
            st.caption("등록된 일정이 없어요.")

    with st.expander("내 메모", expanded=False):
        own_memories = [item for item in memory_rows if item["idol_number"] == chosen_number]
        if not own_memories:
            st.caption("아직 저장된 메모가 없어요.")
        for item in own_memories:
            st.write(item["content"])
            if st.button("이 메모 지우기", key=f"delete-memory-{item['memory_id']}"):
                try:
                    api_client.delete_memory(token, item["memory_id"])
                    st.success("메모를 지웠어요.")
                    st.rerun()
                except api_client.ApiError as exc:
                    st.error(exc.detail)

with main_column:
    st.subheader("지민과 나눈 이야기" if profile["name"] == "지민" else f"{profile['name']}와 나눈 이야기")
    try:
        messages = api_client.history(token, chosen_number)
    except api_client.ApiError as exc:
        st.error(exc.detail)
        messages = []

    for item in messages:
        role = "user" if item["role"] == "user" else "assistant"
        with st.chat_message(role):
            st.write(item["content"])
            image_url = api_client.asset_url(item.get("photo_url"))
            if image_url:
                st.image(image_url, caption="지민이 보낸 사진", width="stretch")

    content = st.chat_input("지민에게 편하게 이야기해 주세요")
    if content:
        with st.chat_message("user"):
            st.write(content)
        with st.chat_message("assistant"):
            stream_result = {"photo_url": None}
            with st.status(f"{profile['name']}이(가) 답을 준비하고 있어요…", expanded=True) as progress:

                def answer_chunks():
                    for event in api_client.stream_message(token, chosen_number, content):
                        if event["event"] == "status":
                            message = event["data"].get("message", "답을 준비하고 있어요.")
                            progress.update(label=message, state="running", expanded=True)
                            progress.write(message)
                            if "사진" in message:
                                progress.write(
                                    "사진 준비에는 시간이 걸릴 수 있어요. 화면을 닫지 말고 잠시 기다려 주세요."
                                )
                        elif event["event"] == "token":
                            text = event["data"].get("text", "")
                            if text:
                                yield text
                        elif event["event"] == "done":
                            stream_result["photo_url"] = event["data"].get("photo_url")

                try:
                    st.write_stream(answer_chunks())
                    progress.update(label="답변을 받았어요.", state="complete", expanded=False)
                    image_url = api_client.asset_url(stream_result["photo_url"])
                    if image_url:
                        st.image(image_url, caption=f"{profile['name']}이(가) 보낸 사진", width="stretch")
                except api_client.ApiError as exc:
                    progress.update(label="응답을 마치지 못했어요.", state="error", expanded=True)
                    if exc.status_code == 401:
                        st.error("로그인이 만료됐어요. 다시 로그인해 주세요.")
                    elif exc.status_code == 422:
                        st.error("메시지 내용을 확인해 주세요.")
                    elif exc.status_code == 404:
                        st.error("아이돌 정보를 찾을 수 없어요.")
                    elif exc.status_code == 502:
                        st.error("사진을 준비하지 못했어요. 잠시 후 새 요청으로 다시 시도해 주세요.")
                    else:
                        st.error(exc.detail)
                else:
                    st.rerun()
