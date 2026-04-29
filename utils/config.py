"""
租房避坑助手 - 配置文件
集中管理所有配置项，支持环境变量覆盖
"""

import os
from typing import Dict, Any

# ========== 基础路径配置 ==========
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data_dir = os.path.join(project_root, "data")
logs_dir = os.path.join(project_root, "logs")

# 数据路径
data_path = os.path.join(data_dir, "rental_db.sqlite")

