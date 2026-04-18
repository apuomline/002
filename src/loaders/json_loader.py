"""JSON 加载器（处理 OpenDataLoader 导出的 JSON）"""

import json
from typing import List, Dict, Any, Optional
from pathlib import Path


class JSONLoader:
    """JSON 加载器，处理 OpenDataLoader 导出的原生 JSON 格式"""

    def __init__(self):
        """初始化 JSON 加载器"""
        pass

    def load(
        self,
        json_path: str,
    ) -> List[Dict[str, Any]]:
        """
        加载 JSON 文件

        Args:
            json_path: JSON 文件路径

        Returns:
            元素列表
        """
        if not Path(json_path).exists():
            raise FileNotFoundError(f"JSON 文件不存在：{json_path}")

        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        return self._parse_json(data, json_path)

    def _parse_json(
        self,
        data: Any,
        source: str,
    ) -> List[Dict[str, Any]]:
        """
        解析 JSON 数据

        Args:
            data: JSON 数据
            source: 源文件路径

        Returns:
            标准化的元素列表
        """
        elements = []

        # 处理不同的 JSON 格式
        if isinstance(data, list):
            # 直接是元素列表
            for item in data:
                if isinstance(item, dict):
                    elements.append(self._normalize_element(item, source))
        elif isinstance(data, dict):
            # 包含 pages 或 elements 的对象
            pages = data.get("pages", [])
            for page_data in pages:
                page_num = page_data.get("page", 0)
                for element in page_data.get("elements", []):
                    normalized = self._normalize_element(element, source)
                    normalized["page"] = page_num
                    elements.append(normalized)

        return elements

    def _normalize_element(
        self,
        element: Dict[str, Any],
        source: str,
    ) -> Dict[str, Any]:
        """
        标准化元素格式

        Args:
            element: 原始元素
            source: 源文件路径

        Returns:
            标准化的元素
        """
        return {
            "text": element.get("text", ""),
            "type": element.get("type", element.get("element_type", "text")),
            "page": element.get("page", 0),
            "bbox": element.get("bbox", []),
            "source": source,
            "metadata": element.get("metadata", {}),
        }

    def load_batch(
        self,
        json_paths: List[str],
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        批量加载 JSON 文件

        Args:
            json_paths: JSON 文件路径列表

        Returns:
            {json_path: elements} 映射
        """
        results = {}

        for json_path in json_paths:
            try:
                elements = self.load(json_path)
                results[json_path] = elements
            except Exception as e:
                print(f"警告：加载 {json_path} 失败：{e}")
                results[json_path] = []

        return results

    def save(
        self,
        elements: List[Dict[str, Any]],
        output_path: str,
    ) -> None:
        """
        保存元素为 JSON 文件

        Args:
            elements: 元素列表
            output_path: 输出路径
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(elements, f, ensure_ascii=False, indent=2)
