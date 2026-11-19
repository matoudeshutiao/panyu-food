# -*- coding: utf-8 -*-
"""数据访问层基类，封装通用增删改查。"""


class BaseRepository:
    """所有 Repository 的父类。

    通过构造函数注入 session，便于单元测试时替换为内存数据库。
    """

    def __init__(self, session):
        self.session = session

    def find_by_id(self, entity_id):
        """按主键查询，由子类实现。"""
        raise NotImplementedError

    def save(self, entity):
        """新增或更新实体。"""
        self.session.add(entity)
        self.session.commit()
        return entity

    def delete(self, entity):
        """删除实体。"""
        self.session.delete(entity)
        self.session.commit()
