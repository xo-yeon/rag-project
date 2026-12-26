"""Vercel 진입점: Streamlit 화면을 ASGI 앱으로 내보낸다. 로컬: uvicorn server:app"""
import streamlit as st

app = st.App("ui/streamlit_app.py")
