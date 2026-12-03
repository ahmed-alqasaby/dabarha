from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://daberha:daberha@127.0.0.1:5433/daberha"
    app_port: int = 8088

    # Meta app: App Dashboard → App settings → Basic.
    meta_app_id: str
    meta_app_secret: str
    # Any string you choose; Meta echoes it back when it verifies the callback URL.
    meta_verify_token: str
    # WhatsApp → API Setup: system-user token and the WhatsApp Business Account id. Only the worker
    # (sending) needs them; receiving needs just the app id, secret and verify token above.
    whatsapp_token: str = ""
    whatsapp_waba_id: str = ""
    graph_api_base: str = "https://graph.facebook.com"
    graph_api_version: str = "v27.0"

    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "huggingface.co/IFM/Jais-3-0.9B-GGUF:latest"

    store_name: str = "نورا فاشون"

    @property
    def graph_url(self) -> str:
        return f"{self.graph_api_base}/{self.graph_api_version}"


settings = Settings()
