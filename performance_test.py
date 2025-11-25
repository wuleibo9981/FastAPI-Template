"""性能测试脚本"""

import asyncio
import time
from typing import List
from tortoise import Tortoise

from src.models.admin import User, Dept
from src.repositories.user import user_repository
from src.services.user_service import user_service
from src.settings.config import settings


async def init_db():
    """初始化数据库连接"""
    await Tortoise.init(config=settings.TORTOISE_ORM)
    await Tortoise.generate_schemas()


async def create_test_data():
    """创建测试数据"""
    print("开始创建测试数据...")
    
    # 创建部门
    dept_list = []
    for i in range(5):
        dept = await Dept.create(
            name=f"测试部门{i+1}",
            dept_key=f"test_dept_{i+1}",
            status=1
        )
        dept_list.append(dept)
    
    # 创建用户并分配到不同部门
    for i in range(100):
        dept = dept_list[i % 5]  # 循环分配到5个部门
        await User.create(
            username=f"test_user_{i+1}",
            email=f"test{i+1}@example.com",
            password="hashed_password",
            dept_id=dept.id,
            is_active=True
        )
    
    print(f"创建了100个用户和5个部门")


async def test_original_performance():
    """测试原始性能（模拟N+1问题的性能）"""
    print("\n=== 测试原始性能（模拟N+1问题） ===")
    
    # 获取用户列表
    start_time = time.time()
    users = await user_repository.model.all().limit(20)
    
    # 模拟原始的N+1查询方式
    original_start = time.time()
    user_data_list = []
    for user in users:
        user_dict = await user.to_dict(m2m=True, exclude_fields=["password"])
        dept_id = user_dict.get("dept_id")
        if dept_id:
            # 这里模拟原始的N+1查询
            dept = await Dept.get(id=dept_id)
            user_dict["dept"] = await dept.to_dict()
        else:
            user_dict["dept"] = {}
        user_data_list.append(user_dict)
    original_time = time.time() - original_start
    
    print(f"N+1查询方式处理20个用户耗时: {original_time:.4f}秒")


async def test_optimized_performance():
    """测试优化后性能"""
    print("\n=== 测试优化后性能 ===")
    
    # 使用优化后的服务方法
    optimized_start = time.time()
    result = await user_service.get_user_list(page=1, page_size=20)
    optimized_time = time.time() - optimized_start
    
    print(f"优化后处理20个用户耗时: {optimized_time:.4f}秒")
    print(f"返回数据总数: {result.total}")
    print(f"页面数据数量: {len(result.data)}")


async def test_database_queries():
    """测试数据库查询优化"""
    print("\n=== 测试数据库查询优化 ===")
    
    # 测试批量查询性能
    batch_start = time.time()
    users = await user_repository.model.all().limit(50)
    
    # 提取部门ID并批量查询
    dept_ids = set()
    for user in users:
        if user.dept_id:
            dept_ids.add(user.dept_id)
    
    depts = await Dept.filter(id__in=list(dept_ids)).all()
    dept_dict = {dept.id: await dept.to_dict() for dept in depts}
    
    # 关联数据
    user_data_list = []
    for user in users:
        user_dict = await user.to_dict(m2m=True, exclude_fields=["password"])
        user_dict["dept"] = dept_dict.get(user.dept_id, {})
        user_data_list.append(user_dict)
    
    batch_time = time.time() - batch_start
    print(f"批量查询方式处理50个用户耗时: {batch_time:.4f}秒")


async def run_performance_tests():
    """运行性能测试"""
    print("开始性能测试...")
    
    await init_db()
    await create_test_data()
    
    await test_original_performance()
    await test_optimized_performance()
    await test_database_queries()
    
    print("\n性能测试完成！")
    
    # 关闭数据库连接
    await Tortoise.close_connections()


if __name__ == "__main__":
    asyncio.run(run_performance_tests())