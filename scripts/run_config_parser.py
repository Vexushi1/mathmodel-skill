#!/usr/bin/env python3
"""Shared static reader for embedded stage RUN_CONFIG declarations.

This module owns only the syntax-level extraction shared by delivery and
returned-execution validators. Field policy remains in the callers and
core/user_execution_contract.yaml.
"""
from __future__ import annotations

import ast
from execution_protocol import is_source_receipt
from dataclasses import dataclass
from typing import Any

CONFIG_NAMES = ("RUN_CONFIG",)
RETIRED_CONFIG_NAMES = {"FULL_FIDELITY_CONFIG", "FULL_RUN_CONFIG"}


class RetiredConfigError(ValueError):
    """A retired configuration name was found in executable source."""


@dataclass(frozen=True)
class EmbeddedConfigMessages:
    non_mapping: str
    missing: str
    multiple: str


DELIVERY_MESSAGES = EmbeddedConfigMessages(
    non_mapping="{name}必须为字典常量",
    missing="缺少RUN_CONFIG字典常量",
    multiple="同一脚本只能定义一个受支持运行配置，当前检测到: {names}",
)
RETURNED_EXECUTION_MESSAGES = EmbeddedConfigMessages(
    non_mapping="已交付阶段代码中的{name}必须为字典常量",
    missing="已交付阶段代码缺少RUN_CONFIG字典常量",
    multiple="已交付阶段代码只能定义一个受支持运行配置，当前检测到: {names}",
)


def reject_retired_config_names(text: str, *, backend: str = "python") -> None:
    """Reject retired declarations before a writer opens a project transaction."""
    if backend == "matlab":
        from matlab_code_checks import tokenize
        tokens = tokenize(text)
        names = (token.value for index, token in enumerate(tokens)
                 if token.kind == "identifier" and (index == 0 or tokens[index - 1].value != "."))
    elif backend == "python":
        names = (node.id for node in ast.walk(ast.parse(text)) if isinstance(node, ast.Name))
    else:
        raise ValueError(f"不支持的代码后端: {backend}")
    retired = sorted(RETIRED_CONFIG_NAMES.intersection(names))
    if retired:
        raise RetiredConfigError("旧配置名已退役: " + ", ".join(retired) + "。请使用RUN_CONFIG，旧项目按原固定提交运行")


def parse_embedded_config(
    text: str,
    *,
    messages: EmbeddedConfigMessages,
    backend: str = "python",
) -> tuple[str, dict[str, Any]]:
    """Return exactly one supported top-level literal config, fail closed otherwise."""
    if backend == "matlab":
        from matlab_code_checks import parse_config
        return parse_config(text)
    if backend != "python":
        raise ValueError(f"不支持的代码后端: {backend}")
    reject_retired_config_names(text, backend=backend)
    tree = ast.parse(text)
    found: list[tuple[str, dict[str, Any]]] = []
    declarations: list[ast.AST] = []
    for node in tree.body:
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        matched = [
            target.id
            for target in targets
            if isinstance(target, ast.Name) and target.id in CONFIG_NAMES
        ]
        if not matched:
            continue
        value = ast.literal_eval(node.value)
        if not isinstance(value, dict):
            raise ValueError(messages.non_mapping.format(name=matched[0]))
        found.extend((name, value) for name in matched)
        declarations.append(node)
    if not found:
        raise ValueError(messages.missing)
    if len(found) != 1:
        names = ", ".join(name for name, _ in found)
        raise ValueError(messages.multiple.format(names=names))
    if is_source_receipt(found[0][1].get("run_receipt_protocol_version")):
        mutation_methods = {"update", "setdefault", "pop", "popitem", "clear", "__setitem__", "__delitem__"}
        if "ordinary_experiments" in found[0][1]:
            mutation_methods.update({"extend", "append", "remove", "insert", "reverse", "sort"})

        def root_name(node: ast.AST) -> str | None:
            while isinstance(node, (ast.Attribute, ast.Subscript)):
                node = node.value
            return node.id if isinstance(node, ast.Name) else None
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr, ast.AugAssign)) and node not in declarations:
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                if any(root_name(target) in CONFIG_NAMES for target in targets):
                    raise ValueError("RUN_CONFIG禁止局部重定义或后续覆盖")
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Del) and node.id in CONFIG_NAMES:
                raise ValueError("RUN_CONFIG禁止后续删除")
            if isinstance(node, (ast.Attribute, ast.Subscript)) and isinstance(node.ctx, (ast.Store, ast.Del)) and root_name(node) in CONFIG_NAMES:
                raise ValueError("RUN_CONFIG禁止后续覆盖或删除字段")
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and root_name(node.func.value) in CONFIG_NAMES
                    and node.func.attr in mutation_methods):
                raise ValueError("RUN_CONFIG禁止后续动态修改")
        for node in ast.walk(declarations[0]):
            if isinstance(node, ast.Dict):
                keys = [ast.literal_eval(key) for key in node.keys if key is not None]
                if len(keys) != len(set(keys)):
                    raise ValueError("RUN_CONFIG字典字段重复")
    return found[0]
