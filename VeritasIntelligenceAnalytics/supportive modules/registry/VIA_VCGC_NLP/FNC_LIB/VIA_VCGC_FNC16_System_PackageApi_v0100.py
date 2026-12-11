#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA NLP Application System public API."""
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(VIA_VCGC_ENG01 搬家時注入;graceful) =====
try:
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_p = _sa_Path(__file__).resolve()
    while _sa_p.parent != _sa_p:
        if (_sa_p / "supportive modules" / "VIA_SuperAccel_Module.py").exists():
            if str(_sa_p / "supportive modules") not in _sa_sys.path:
                _sa_sys.path.insert(0, str(_sa_p / "supportive modules"))
            break
        _sa_p = _sa_p.parent
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None
# ===== [VIA:ACCEL-BRIDGE:END] =====

from VIA_VCGC_NLP.FNC_LIB.VIA_VCGC_FNC11_Ingest_BundleOps_v0100 import export_reconstruction_package, read_document_bundle
from VIA_VCGC_NLP.CLS.VIA_VCGC_CLS07_Reconstruct_CodeReconstruction_v0100 import CodeDiscussionReconstructor
from VIA_VCGC_NLP.CLS.VIA_VCGC_CLS17_Model_CpuAugmentation_v0100 import CPUNLPAugmentor, decode_bytes_with_cpu_detector
from VIA_VCGC_NLP.CLS.VIA_VCGC_CLS09_Reconstruct_ContentRoles_v0100 import ContentRoleAnalyzer
from VIA_VCGC_NLP.CLS.VIA_VCGC_CLS01_MindMap_DiscussionOps_v0100 import DiscussionKnowledgeReconstructor
from VIA_VCGC_NLP.CLS.VIA_VCGC_CLS13_Reconstruct_InstructionOps_v0100 import InstructionReconstructor
from VIA_VCGC_NLP.CLS.VIA_VCGC_CLS14_Reconstruct_ModuleComposition_v0100 import ModuleCompositionRegistry
from VIA_VCGC_NLP.CLS.VIA_VCGC_CLS30_System_SystemManager_v0100 import VIASystemManager, build_default_system_manager
from VIA_VCGC_NLP.FNC_LIB.VIA_VCGC_FNC03_MindMap_MindmapEvolution_v0100 import build_mind_map_evolution, load_previous_reconstruction
from VIA_VCGC_NLP.CLS.VIA_VCGC_CLS25_System_Engine_v0100 import VIAEngine
from VIA_VCGC_NLP.FNC_LIB.VIA_VCGC_FNC09_Model_Evaluation_v0100 import TopicThresholdCalibrator, evaluate_topic_output
from VIA_VCGC_NLP.CLS.VIA_VCGC_CLS29_System_Schemas_v0100 import ProcessRequest, ProcessResult
from VIA_VCGC_NLP.CLS.VIA_VCGC_CLS06_Summarize_Summarization_v0100 import CompleteEvidenceSummarizer, SUMMARY_SCHEMA

__all__ = [
    "VIAEngine",
    "ProcessRequest",
    "ProcessResult",
    "TopicThresholdCalibrator",
    "evaluate_topic_output",
    "DiscussionKnowledgeReconstructor",
    "CodeDiscussionReconstructor",
    "CPUNLPAugmentor",
    "ContentRoleAnalyzer",
    "decode_bytes_with_cpu_detector",
    "InstructionReconstructor",
    "ModuleCompositionRegistry",
    "VIASystemManager",
    "build_default_system_manager",
    "build_mind_map_evolution",
    "load_previous_reconstruction",
    "read_document_bundle",
    "export_reconstruction_package",
    "CompleteEvidenceSummarizer",
    "SUMMARY_SCHEMA",
]
__version__ = "1.8.0"
