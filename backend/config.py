import os
from pathlib import Path
from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')

def llm_config(runtime=None):
    values = {'base_url': os.getenv('LLM_BASE_URL', 'https://open.bigmodel.cn/api/paas/v4'), 'api_key': os.getenv('LLM_API_KEY', ''), 'model': os.getenv('LLM_MODEL', 'glm-5.3-flash')}
    if runtime:
        values.update({k: v for k, v in runtime.model_dump().items() if v})
    return values
