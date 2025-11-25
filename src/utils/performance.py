"""性能监控工具模块"""

import time
import functools
from typing import Callable, Any
from log import logger


def performance_monitor(func: Callable) -> Callable:
    """
    性能监控装饰器
    记录函数执行时间和其他性能指标
    """
    @functools.wraps(func)
    async def wrapper(*args, **kwargs) -> Any:
        start_time = time.time()
        try:
            result = await func(*args, **kwargs)
            execution_time = time.time() - start_time
            
            logger.info(
                f"Performance - Function: {func.__name__}, "
                f"Execution Time: {execution_time:.4f}s, "
                f"Args Count: {len(args)}"
            )
            
            return result
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(
                f"Performance - Function: {func.__name__} failed, "
                f"Execution Time: {execution_time:.4f}s, "
                f"Error: {str(e)}"
            )
            raise
    
    return wrapper


def cache_performance_monitor(func: Callable) -> Callable:
    """
    缓存性能监控装饰器
    监控缓存命中率和性能
    """
    cache_stats = {
        "hits": 0,
        "misses": 0,
        "total_calls": 0
    }
    
    @functools.wraps(func)
    async def wrapper(*args, **kwargs) -> Any:
        cache_key = f"{func.__name__}:{str(args)}:{str(sorted(kwargs.items()))}"
        cache_stats["total_calls"] += 1
        
        start_time = time.time()
        try:
            result = await func(*args, **kwargs)
            execution_time = time.time() - start_time
            
            # 检查结果是否来自缓存（这需要函数内部支持）
            is_cached = kwargs.get('_from_cache', False)
            if is_cached:
                cache_stats["hits"] += 1
            else:
                cache_stats["misses"] += 1
            
            hit_rate = cache_stats["hits"] / cache_stats["total_calls"] * 100 if cache_stats["total_calls"] > 0 else 0
            
            logger.info(
                f"Cache Performance - Function: {func.__name__}, "
                f"Execution Time: {execution_time:.4f}s, "
                f"Cache Hit Rate: {hit_rate:.2f}% "
                f"(Hits: {cache_stats['hits']}, Misses: {cache_stats['misses']})"
            )
            
            return result
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(
                f"Cache Performance - Function: {func.__name__} failed, "
                f"Execution Time: {execution_time:.4f}s, "
                f"Error: {str(e)}"
            )
            raise
    
    # 添加获取统计信息的方法
    wrapper.get_cache_stats = lambda: cache_stats
    return wrapper


def db_query_monitor(func: Callable) -> Callable:
    """
    数据库查询监控装饰器
    监控数据库查询性能
    """
    @functools.wraps(func)
    async def wrapper(*args, **kwargs) -> Any:
        start_time = time.time()
        try:
            result = await func(*args, **kwargs)
            execution_time = time.time() - start_time
            
            # 记录查询信息
            query_info = {
                'function': func.__name__,
                'execution_time': execution_time,
                'args_count': len(args)
            }
            
            logger.info(
                f"DB Query - Function: {func.__name__}, "
                f"Execution Time: {execution_time:.4f}s"
            )
            
            return result
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(
                f"DB Query - Function: {func.__name__} failed, "
                f"Execution Time: {execution_time:.4f}s, "
                f"Error: {str(e)}"
            )
            raise
    
    return wrapper