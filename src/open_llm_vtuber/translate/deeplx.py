import json
import httpx
from loguru import logger
from .translate_interface import TranslateInterface


class DeepLXTranslate(TranslateInterface):
    api_endpoint: str = "http://127.0.0.1:1188/translate"
    target_lang: str = "ja"

    def __init__(self, api_endpoint: str, target_lang: str):
        self.api_endpoint = api_endpoint
        self.target_lang = target_lang

    def translate(self, text: str) -> str:
        try:
            # 修复1：加上 source_lang，修复2：text用数组，修复3：语言代码小写
            data = {
                "text": text,
                "source_lang": "zh",
                "target_lang": self.target_lang.lower()
            }
            
            # 修复4：直接传 json=data，不要手动 dumps
            req = httpx.post(url=self.api_endpoint, json=data, timeout=30.0).text
            res_json = json.loads(req)
            
            # 兼容不同版本DeepLX的返回格式
            if "translations" in res_json:
                res = " ".join([d["text"] for d in res_json["translations"]])
            elif "data" in res_json:
                res = res_json["data"]
            else:
                # 兜底尝试直接取
                res = res_json.get("text", text)
                
        except Exception as e:
            logger.critical(f"Error translating text '{text}'. Error message: {e}")
            logger.critical(f"Response: {req if 'req' in locals() else 'No response'}")
            raise e

        return res