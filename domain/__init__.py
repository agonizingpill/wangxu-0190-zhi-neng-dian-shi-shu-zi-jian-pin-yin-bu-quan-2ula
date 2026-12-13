"""智能电视数字键拼音补全。按命令和资源名称注册业务入口。"""
from domain import index_show_handler
from domain import configure_handler
from domain import keypress_handler
from domain import complete_handler
from domain import play_handler

ACTIONS = {
    'index_show': index_show_handler,
    'configure': configure_handler,
    'keypress': keypress_handler,
    'complete': complete_handler,
    'play': play_handler,
}
TABLES = {module.TABLE: module.Model for module in ACTIONS.values()}
NAME = '智能电视数字键拼音补全'
