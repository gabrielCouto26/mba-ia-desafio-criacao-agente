"""Subpacote dos agentes: reexporta o App e o agente raiz (forma usada também pelo `adk web`)."""

from aurora.agentes.agent import app, root_agent

__all__ = ["app", "root_agent"]
