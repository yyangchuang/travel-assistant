"""测试环境隔离：不连真实数据库、不调用真实 LLM，全部走确定性兜底。"""

import os

os.environ["DATABASE_URL"] = ""
os.environ["DEEPSEEK_API_KEY"] = ""
os.environ["WEATHER_API_KEY"] = ""