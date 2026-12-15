"""A fresh, problem-specific draw.io specification for generator and integration tests."""


def base_spec(*, layout_mode: str = "explicit") -> dict:
    nodes = [
        {
            "id": "n_target",
            "label": "观测目标 T",
            "semantic_role": "object",
            "symbol_refs": ["T"],
            "source_anchor": "模型论文框架.md#Q1-对象",
            "group_id": None,
            "shape": "rounded_rect",
            "emphasis": "primary",
            "geometry": {"x": 80, "y": 120, "width": 180, "height": 70},
        },
        {
            "id": "n_boundary",
            "label": "可见边界 g(T)=0",
            "semantic_role": "boundary",
            "symbol_refs": ["g(T)"],
            "source_anchor": "模型论文框架.md#式-6",
            "group_id": None,
            "shape": "diamond",
            "emphasis": "risk",
            "geometry": {"x": 420, "y": 120, "width": 190, "height": 90},
        },
        {
            "id": "n_state",
            "label": "临界可见状态",
            "semantic_role": "state",
            "symbol_refs": ["z=1"],
            "source_anchor": "模型论文框架.md#Q1-状态",
            "group_id": None,
            "shape": "rounded_rect",
            "emphasis": "secondary",
            "geometry": {"x": 750, "y": 120, "width": 170, "height": 70},
        },
    ]
    edges = [
        {
            "id": "e_constraint",
            "source": "n_target",
            "target": "n_boundary",
            "relation_type": "constrains",
            "direction": "forward",
            "label": "遮蔽约束",
            "source_anchor": "模型论文框架.md#式-6",
            "formula_refs": ["F6"],
            "waypoints": [],
        },
        {
            "id": "e_switch",
            "source": "n_boundary",
            "target": "n_state",
            "relation_type": "switches_to",
            "direction": "forward",
            "label": "越过临界值",
            "source_anchor": "模型论文框架.md#Q1-判定条件",
            "formula_refs": ["F7"],
            "waypoints": [],
        },
    ]
    if layout_mode != "explicit":
        for node in nodes:
            node.pop("geometry")
    return {
        "spec_version": "1.0.0",
        "figure_id": "MF-Q1-01",
        "question_id": "Q1",
        "diagram_type": "critical_state",
        "core_question": "遮蔽约束如何决定目标的临界可见状态？",
        "core_conclusion": "边界函数变号触发可见状态切换。",
        "framework_anchor": "模型论文框架.md#Q1-机理图",
        "backend": "drawio",
        "layout_mode": layout_mode,
        "semantic_anchors": {
            "model": ["模型论文框架.md#Q1-模型"],
            "formulas": ["F6", "F7"],
            "constraints": ["C1"],
            "assumptions": ["A2"],
            "code": ["问题一求解.py:is_visible"],
            "result_evidence": [],
        },
        "canvas": {
            "width": 1000,
            "height": 700,
            "orientation": "landscape",
            "target_use": "paper",
            "target_width_mm": 150,
        },
        "groups": [],
        "nodes": nodes,
        "edges": edges,
        "artifact": {
            "spec_source": "figures/source/q1_occlusion.mechanism.yaml",
            "editable_source": "figures/source/q1_occlusion.drawio",
            "preview": None,
            "final_exports": ["figures/q1_occlusion.pdf", "figures/q1_occlusion.svg"],
            "spec_sha256": None,
            "drawio_sha256": None,
            "preview_sha256": None,
            "validation_status": "pending",
            "visual_review_status": "pending",
        },
    }


def roadmap_spec(entries=None):
    """One visible step per registered question. Order and IDs need not be contiguous."""
    if entries is None:
        entries = {
            "Q1": {"semantic_revision": 1, "semantic_identity_hash": "1" * 64},
            "Q3": {"semantic_revision": 2, "semantic_identity_hash": "2" * 64,
                   "depends_on": [{"question": "Q1", "kind": "model"}]},
        }
    spec = base_spec()
    spec.update(
        diagram_type="solution_roadmap", figure_id="MF-route", question_id=next(iter(entries)),
        question_models={q: {key: e[key] for key in ("semantic_revision", "semantic_identity_hash")}
                         for q, e in entries.items()},
        core_question="各问如何确定配送方案？", core_conclusion="由配送范围确定分区内的调度方案。",
        framework_anchor="模型论文框架.md#各问模型与结果", nodes=[], edges=[],
    )
    spec["semantic_anchors"] = {key: [] for key in spec["semantic_anchors"]}
    for i, (q, entry) in enumerate(entries.items()):
        anchor = f"模型论文框架.md#{q}"
        spec["semantic_anchors"]["model"].append(anchor)
        spec["nodes"].append({
            "id": f"n{q}", "question_id": q, "label": f"问题{q[1:]} 确定配送区域",
            "semantic_role": "outcome", "symbol_refs": [], "source_anchor": anchor,
            "group_id": None, "shape": "rect", "emphasis": "secondary" if i else "primary",
            "geometry": {"x": 60 + (i % 3) * 315, "y": 80 + (i // 3) * 175, "width": 230, "height": 75},
        })
        for dep in entry.get("depends_on", []):
            spec["edges"].append({
                "id": f"transfer{len(spec['edges'])}", "source": "n" + dep["question"], "target": "n" + q,
                "direction": "forward", "relation_type": "flows_to", "dependency_kind": dep["kind"],
                "label": "配送区域边界", "source_anchor": anchor, "formula_refs": [], "waypoints": [],
            })
    spec["artifact"].update(spec_source="figures/source/solution_roadmap.mechanism.yaml",
                            editable_source="figures/source/solution_roadmap.drawio",
                            final_exports=["figures/solution_roadmap.svg"])
    return spec
