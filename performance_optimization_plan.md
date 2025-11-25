# FastAPI项目性能优化方案

## 1. 当前性能状况分析

### 1.1 项目架构
- 使用FastAPI + Tortoise ORM + Redis的现代化架构
- 实现了三层架构：API层、服务层、仓储层
- 已实现基础缓存机制和中间件

### 1.2 已实现的性能优化措施
- Redis缓存机制
- 数据库连接池配置
- 中间件优化
- 分页查询实现

## 2. 性能优化建议

### 2.1 数据库查询优化

#### 2.1.1 优化N+1查询问题
**问题**: 在`user_service.py`的`_transform_user_list_with_dept`方法中存在N+1查询问题：
```python
for obj in items:
    dept_id = user_dict.pop("dept_id", None)
    if dept_id:
        dept_obj = await dept_repository.get(id=dept_id)  # N+1查询
```

**优化方案**:
```python
# 修改 /workspace/src/services/user_service.py
async def _transform_user_list_with_dept(self, items) -> list[dict]:
    """转换用户列表数据并关联部门信息 - 优化N+1查询"""
    data = []
    
    # 提取所有部门ID
    dept_ids = set()
    user_dicts = []
    for obj in items:
        user_dict = await obj.to_dict(m2m=True, exclude_fields=["password"])
        dept_id = user_dict.get("dept_id")
        if dept_id:
            dept_ids.add(dept_id)
        user_dicts.append((user_dict, dept_id))
    
    # 批量查询部门信息
    dept_dict = {}
    if dept_ids:
        depts = await dept_repository.model.filter(id__in=list(dept_ids)).all()
        dept_dict = {dept.id: await dept.to_dict() for dept in depts}
    
    # 关联部门信息
    for user_dict, dept_id in user_dicts:
        user_dict["dept"] = dept_dict.get(dept_id, {})
        data.append(user_dict)
    
    return data
```

#### 2.1.2 优化数据库查询字段
**问题**: 使用`to_dict(m2m=True)`可能查询不必要的关联字段。

**优化方案**: 
- 在查询时指定需要的字段
- 使用`select_related`和`prefetch_related`优化关联查询

### 2.2 缓存优化

#### 2.2.1 实现更智能的缓存策略
当前已实现基础缓存，建议增加：

1. **缓存预热机制**:
```python
# 在应用启动时预热常用数据
async def cache_warmup():
    """缓存预热"""
    # 预加载常用配置数据
    await role_repository.model.all()  # 预加载角色
    await menu_repository.model.all()  # 预加载菜单
```

2. **缓存层级优化**:
- 实现多级缓存（内存+Redis）
- 实现缓存穿透防护

#### 2.2.2 缓存键优化
```python
# 优化缓存键生成，避免键冲突
def generate_cache_key(prefix: str, resource_id: int = None, **kwargs):
    """生成标准化缓存键"""
    key_parts = [prefix]
    if resource_id:
        key_parts.append(str(resource_id))
    
    # 按参数名排序，确保相同参数生成相同键
    sorted_params = sorted(kwargs.items())
    if sorted_params:
        param_str = "_".join(f"{k}:{v}" for k, v in sorted_params)
        key_parts.append(param_str)
    
    return ":".join(key_parts)
```

### 2.3 应用层性能优化

#### 2.3.1 异步优化
**问题**: 部分同步操作可能阻塞异步流程。

**优化方案**:
- 确保所有数据库操作使用异步方法
- 避免在异步函数中使用同步操作

#### 2.3.2 中间件优化
当前中间件较多，建议：
- 评估中间件必要性
- 优化中间件执行顺序
- 对中间件进行性能监控

### 2.4 代码层面优化

#### 2.4.1 实现数据库查询优化
修改`core/crud.py`以支持更高效的查询：

```python
# 优化CRUD基类，支持关联查询
async def list_with_joins(
    self, 
    page: int, 
    page_size: int, 
    search: Q = Q(), 
    order: list = [],
    select_related: list = [],
    prefetch_related: list = []
) -> tuple[Total, list[ModelType]]:
    """支持关联查询的列表方法"""
    query = self.model.filter(search)
    
    # 添加关联查询
    if select_related:
        query = query.select_related(*select_related)
    if prefetch_related:
        query = query.prefetch_related(*prefetch_related)
    
    return await query.count(), await query.offset((page - 1) * page_size).limit(
        page_size
    ).order_by(*order)
```

#### 2.4.2 批量操作优化
实现批量操作以减少数据库交互次数：

```python
async def bulk_create(self, objects: list[CreateSchemaType]) -> list[ModelType]:
    """批量创建"""
    obj_dicts = [obj.model_dump() if hasattr(obj, 'model_dump') else obj for obj in objects]
    created_objects = await self.model.bulk_create([self.model(**obj_dict) for obj_dict in obj_dicts])
    return created_objects

async def bulk_update(self, objects: list[UpdateSchemaType]) -> int:
    """批量更新"""
    updated_count = 0
    for obj in objects:
        await self.update(obj.id, obj)
        updated_count += 1
    return updated_count
```

### 2.5 配置优化

#### 2.5.1 数据库连接池优化
当前配置已经合理，但可以进一步优化：

```python
# 在 settings/config.py 中
@property
def TORTOISE_ORM(self) -> dict:
    if self.DB_ENGINE == "postgres":
        return {
            "connections": {
                "default": {
                    "engine": "tortoise.backends.asyncpg",
                    "credentials": {
                        "host": self.DB_HOST,
                        "port": self.DB_PORT,
                        "user": self.DB_USER,
                        "password": self.DB_PASSWORD,
                        "database": self.DB_NAME,
                        # 优化连接池配置
                        "minsize": 5,  # 增加最小连接数
                        "maxsize": 50,  # 增加最大连接数
                        "max_queries": 50000,
                        "max_inactive_connection_lifetime": 300,
                        "timeout": 30,  # 减少超时时间
                        "command_timeout": 60,
                    },
                }
            },
            # ... 其他配置
        }
```

#### 2.5.2 Redis连接池优化
当前Redis连接池配置已较合理，但可以增加更多配置选项：

```python
# 在 utils/cache.py 中
async def connect(self):
    """连接Redis - 优化连接池"""
    if self.redis is None:
        try:
            self.redis = redis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True,
                max_connections=50,  # 增加最大连接数
                retry_on_timeout=True,
                socket_keepalive=True,  # 启用连接保持
                socket_keepalive_options={},
                health_check_interval=30,  # 健康检查间隔
                retry=redis.Retry(redis.Backoff.exponential(), 3)  # 重试机制
            )
            # 测试连接
            await self.redis.ping()
            logger.info("Redis连接成功")
        except Exception as e:
            logger.warning(f"Redis连接失败: {str(e)}，缓存功能将被禁用")
            self.redis = None
```

### 2.6 监控和指标

#### 2.6.1 添加性能监控中间件
```python
# 创建性能监控中间件
from time import time
from starlette.middleware.base import BaseHTTPMiddleware

class PerformanceMonitoringMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        start_time = time()
        response = await call_next(request)
        process_time = time() - start_time
        
        # 记录处理时间
        request.state.process_time = process_time
        logger.info(f"Request {request.url.path} took {process_time:.2f}s")
        
        # 添加响应头
        response.headers["X-Response-Time"] = str(process_time)
        return response
```

### 2.7 缓存策略优化

#### 2.7.1 实现缓存降级机制
```python
# 在 cache.py 中添加缓存降级
async def safe_get(self, key: str, fallback_func: callable = None) -> Any | None:
    """安全获取缓存，支持降级"""
    try:
        data = await self.get(key)
        if data is not None:
            return data
        elif fallback_func:
            # 缓存未命中时执行回调函数
            result = await fallback_func()
            await self.set(key, result)
            return result
        return None
    except Exception as e:
        logger.error(f"缓存操作失败: {str(e)}")
        # 降级到直接执行回调函数
        if fallback_func:
            return await fallback_func()
        return None
```

## 3. 性能测试建议

### 3.1 基准测试
- 使用`pytest-benchmark`进行基准测试
- 测试API响应时间
- 测试数据库查询性能

### 3.2 负载测试
- 使用`locust`进行负载测试
- 测试高并发场景下的性能表现

### 3.3 监控指标
- 响应时间
- 吞吐量
- 错误率
- 数据库查询次数
- 缓存命中率

## 4. 实施优先级

### P0 (立即实施)
1. 修复N+1查询问题
2. 优化数据库查询字段
3. 添加数据库索引

### P1 (短期实施)
1. 实现缓存预热
2. 优化连接池配置
3. 添加性能监控

### P2 (中期实施)
1. 实现更复杂的缓存策略
2. 批量操作优化
3. 全面的性能测试

## 5. 预期性能提升

通过以上优化措施，预期可以实现：
- API响应时间减少30-50%
- 数据库查询次数减少60-80%（解决N+1问题）
- 系统吞吐量提升40-60%
- 内存使用效率提升20-30%