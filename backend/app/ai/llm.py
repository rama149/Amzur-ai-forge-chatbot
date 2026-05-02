from langchain_openai import ChatOpenAI

from app.core.config import settings


def build_chat_llm() -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.llm_model,
        base_url=settings.litellm_proxy_url,
        api_key=settings.litellm_api_key,
        timeout=30,
        max_retries=2,
    )
