"""
数据处理模块 - 理财师前置管理数据看板V2
负责数据加载、清洗、标准化和基础计算
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import re


def standardize_name(name):
    """标准化理财师姓名：去除空格、统一格式"""
    if pd.isna(name) or name is None:
        return None
    # 去除空格，统一格式
    name = str(name).strip()
    return name


def load_touch_data(file_path):
    """
    加载客户触达统计数据
    处理特殊的Excel格式（第0行是主标题，第1行是子标题）
    """
    try:
        # 读取Excel，跳过第一行标题
        df = pd.read_excel(file_path, header=1)
        
        # 重命名列
        df.columns = [
            '主AR大区', '主AR片区', '主AR姓名', '客户数', '综合覆盖率',
            '服务次数', '服务客户数', '高质量服务客户数', '高质量客户占比',
            '陪访客户数', '陪访覆盖率', '活动人数', '活动覆盖率',
            '存续客户数', '存续覆盖率', '服务记录人数', '服务记录覆盖率',
            '商机客户数', '商机/触达占比', 'PPL金额USD', '打款客户数',
            '打款/触达', '打款金额USD', '海投打款金额USD', '主AR备用'
        ]
        
        # 删除全空行
        df = df.dropna(subset=['主AR姓名'])
        
        # 标准化姓名
        df['主AR姓名'] = df['主AR姓名'].apply(standardize_name)
        
        # 清理百分比列 - 转换为数值
        percent_cols = ['综合覆盖率', '高质量客户占比', '陪访覆盖率', '活动覆盖率', 
                       '存续覆盖率', '服务记录覆盖率', '商机/触达占比', '打款/触达']
        
        for col in percent_cols:
            if col in df.columns:
                df[col] = df[col].apply(lambda x: _parse_percent(x))
        
        # 清理数值列
        numeric_cols = ['客户数', '服务次数', '服务客户数', '高质量服务客户数',
                       '陪访客户数', '活动人数', '存续客户数', '服务记录人数',
                       '商机客户数', '打款客户数']
        
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        
        return df
    except Exception as e:
        print(f"加载触达数据失败: {e}")
        return pd.DataFrame()


def _parse_percent(val):
    """解析百分比值，返回小数（0-1）"""
    if pd.isna(val):
        return 0.0
    if isinstance(val, (int, float)):
        return float(val) / 100 if val > 1 else float(val)
    val_str = str(val).strip()
    if '%' in val_str:
        try:
            return float(val_str.replace('%', '').strip()) / 100
        except:
            return 0.0
    if val_str == '--' or val_str == '-':
        return 0.0
    try:
        return float(val_str)
    except:
        return 0.0


def load_order_data(file_path):
    """
    加载出单业绩数据
    """
    try:
        df = pd.read_excel(file_path)
        
        # 转换日期
        if '日期时间' in df.columns:
            df['日期时间'] = pd.to_datetime(df['日期时间'], errors='coerce')
        if '确认日期' in df.columns:
            df['确认日期'] = pd.to_datetime(df['确认日期'], errors='coerce')
        
        # 标准化姓名
        if '业绩员工' in df.columns:
            df['业绩员工'] = df['业绩员工'].apply(standardize_name)
        if '订单国内理财师' in df.columns:
            df['订单国内理财师'] = df['订单国内理财师'].apply(standardize_name)
        
        return df
    except Exception as e:
        print(f"加载出单数据失败: {e}")
        return pd.DataFrame()


def load_business_opportunity_data(file_path):
    """
    加载商机线索汇总数据
    数据结构特殊：按片区分组，每个片区下有理财师和商机温度
    格式：片区 | 理财师姓名 | 商机温度 | 数量
    """
    try:
        df = pd.read_excel(file_path, header=1)
        
        # 解析商机数据
        result = []
        current_dept = None
        current_person = None  # 当前理财师
        
        for idx, row in df.iterrows():
            col0 = row.iloc[0] if len(row) > 0 else None  # 片区
            col1 = row.iloc[1] if len(row) > 1 else None  # 理财师
            col2 = row.iloc[2] if len(row) > 2 else None  # 温度
            col3 = row.iloc[3] if len(row) > 3 else None  # 数量
            
            # 跳过总计行
            if str(col0).strip() == '总计':
                continue
            
            # 跳过空行和标题行
            if idx == 0 or str(col0).strip() in ['当前全球主AR片区', ''] and pd.isna(col1):
                continue
            
            # 如果第一列有值（片区名）
            if not pd.isna(col0) and str(col0).strip() and str(col0).strip() not in ['', '(空白)']:
                current_dept = str(col0).strip()
                current_person = None  # 重置当前理财师
                continue
            
            # 如果第二列有值（理财师姓名）
            if not pd.isna(col1) and str(col1).strip() and str(col1).strip() not in ['', '(空白)', '当前全球主AR']:
                name = standardize_name(col1)
                if name:
                    current_person = name
                    # 如果同一行有数量，说明该理财师商机数为0或只有一行
                    if not pd.isna(col3):
                        try:
                            cnt = int(float(col3))
                            if cnt > 0:
                                result.append({
                                    '理财师姓名': name,
                                    '片区': current_dept,
                                    '商机数量': cnt
                                })
                        except:
                            pass
                continue
            
            # 如果第三列有值（商机温度），说明是当前理财师的商机
            if not pd.isna(col2) and current_person:
                temp = str(col2).strip()
                if temp in ['热', '温']:
                    try:
                        cnt = int(float(col3)) if not pd.isna(col3) else 0
                    except:
                        cnt = 0
                    
                    # 查找或创建该理财师记录
                    existing = next((r for r in result if r['理财师姓名'] == current_person), None)
                    if existing:
                        existing['商机数量'] += cnt
                    else:
                        result.append({
                            '理财师姓名': current_person,
                            '片区': current_dept,
                            '商机数量': cnt
                        })
        
        # 转为DataFrame
        result_df = pd.DataFrame(result)
        if result_df.empty:
            return pd.DataFrame({'理财师姓名': [], '商机数量': [], '片区': []})
        
        # 按理财师汇总
        summary = result_df.groupby('理财师姓名').agg({
            '商机数量': 'sum',
            '片区': 'first'
        }).reset_index()
        
        return summary
    except Exception as e:
        print(f"加载商机数据失败: {e}")
        import traceback
        traceback.print_exc()
        return pd.DataFrame()


def get_quarter_info(date=None):
    """
    获取当前季度信息
    返回：季度开始日期、季度结束日期、季度总天数、季度进度
    """
    if date is None:
        date = datetime.now()
    
    month = date.month
    year = date.year
    
    # 确定季度
    if month <= 3:
        quarter = 1
        q_start = datetime(year, 1, 1)
        q_end = datetime(year, 3, 31)
    elif month <= 6:
        quarter = 2
        q_start = datetime(year, 4, 1)
        q_end = datetime(year, 6, 30)
    elif month <= 9:
        quarter = 3
        q_start = datetime(year, 7, 1)
        q_end = datetime(year, 9, 30)
    else:
        quarter = 4
        q_start = datetime(year, 10, 1)
        q_end = datetime(year, 12, 31)
    
    # 季度总天数
    total_days = (q_end - q_start).days + 1
    
    # 已过天数
    elapsed_days = (date - q_start).days + 1
    
    # 季度进度
    progress = elapsed_days / total_days
    
    return {
        'quarter': quarter,
        'year': year,
        'start_date': q_start,
        'end_date': q_end,
        'total_days': total_days,
        'elapsed_days': elapsed_days,
        'progress': progress
    }


def calculate_order_metrics(df_orders, target_name, all_customers):
    """
    计算理财师的出单相关指标
    
    参数：
    - df_orders: 出单业绩DataFrame
    - target_name: 目标理财师姓名
    - all_customers: 该理财师负责的所有客户数
    """
    if df_orders.empty:
        return {
            '有出单客户数': 0,
            '总出单金额': 0,
            '出单笔数': 0,
            '转化率': 0.0,
            '最近出单日期': None,
            '无出单天数': None
        }
    
    today = datetime.now()
    
    # 筛选该理财师的出单记录
    mask = df_orders['业绩员工'] == target_name
    personal_orders = df_orders[mask]
    
    if personal_orders.empty:
        return {
            '有出单客户数': 0,
            '总出单金额': 0,
            '出单笔数': 0,
            '转化率': 0.0,
            '最近出单日期': None,
            '无出单天数': None
        }
    
    # 有出单客户数（去重集团号）
    unique_customers = personal_orders['集团号'].dropna().nunique()
    
    # 总出单金额
    total_amount = personal_orders['订单募集金额人民币'].sum()
    
    # 出单笔数
    order_count = len(personal_orders)
    
    # 转化率
    conversion_rate = unique_customers / all_customers if all_customers > 0 else 0.0
    
    # 最近出单日期
    dates = personal_orders['日期时间'].dropna()
    latest_date = dates.max() if not dates.empty else None
    
    # 无出单天数
    if latest_date:
        if isinstance(latest_date, pd.Timestamp):
            latest_date = latest_date.to_pydatetime()
        days_since = (today - latest_date).days
    else:
        days_since = None
    
    return {
        '有出单客户数': unique_customers,
        '总出单金额': total_amount,
        '出单笔数': order_count,
        '转化率': conversion_rate,
        '最近出单日期': latest_date,
        '无出单天数': days_since
    }


def merge_all_data(touch_df, order_df, opp_df):
    """
    合并所有数据源，构建完整的理财师数据
    """
    if touch_df.empty:
        return pd.DataFrame()
    
    # 从触达数据获取基础信息
    result = touch_df[['主AR大区', '主AR片区', '主AR姓名', '客户数', 
                       '综合覆盖率', '高质量客户占比', '陪访覆盖率', 
                       '活动覆盖率', '存续覆盖率']].copy()
    
    result.rename(columns={
        '主AR大区': '大区',
        '主AR片区': '片区',
        '主AR姓名': '理财师姓名'
    }, inplace=True)
    
    # 合并商机数据
    if not opp_df.empty:
        result = result.merge(
            opp_df[['理财师姓名', '商机数量']], 
            on='理财师姓名', 
            how='left'
        )
    else:
        result['商机数量'] = 0
    
    result['商机数量'] = result['商机数量'].fillna(0).astype(int)
    
    # 计算出单相关指标
    order_metrics_list = []
    for _, row in result.iterrows():
        metrics = calculate_order_metrics(order_df, row['理财师姓名'], row['客户数'])
        metrics['理财师姓名'] = row['理财师姓名']
        order_metrics_list.append(metrics)
    
    order_metrics_df = pd.DataFrame(order_metrics_list)
    
    # 合并出单数据
    if not order_metrics_df.empty:
        result = result.merge(
            order_metrics_df[['理财师姓名', '有出单客户数', '转化率', '无出单天数', '出单笔数']],
            on='理财师姓名',
            how='left'
        )
    else:
        result['有出单客户数'] = 0
        result['转化率'] = 0.0
        result['无出单天数'] = None
        result['出单笔数'] = 0
    
    # 填充空值
    result['有出单客户数'] = result['有出单客户数'].fillna(0).astype(int)
    result['转化率'] = result['转化率'].fillna(0.0)
    result['出单笔数'] = result['出单笔数'].fillna(0).astype(int)
    
    # 计算转化率百分比
    result['转化率_display'] = result['转化率'] * 100
    
    # 判断是否新人（无历史出单记录且客户数>0的较新理财师）
    # 这里简化处理：最近90天内加入的视为新人
    result['是否新人'] = False
    
    return result


def calculate_team_averages(df):
    """
    计算团队平均值（用于相对比较）
    """
    if df.empty:
        return {}
    
    # 只计算有客户数的理财师
    valid_df = df[df['客户数'] > 0]
    
    if valid_df.empty:
        return {}
    
    return {
        '平均综合覆盖率': valid_df['综合覆盖率'].mean(),
        '平均高质量占比': valid_df['高质量客户占比'].mean(),
        '平均陪访覆盖率': valid_df['陪访覆盖率'].mean(),
        '平均活动覆盖率': valid_df['活动覆盖率'].mean(),
        '平均存续覆盖率': valid_df['存续覆盖率'].mean(),
        '平均商机数': valid_df['商机数量'].mean(),
        '平均转化率': valid_df['转化率'].mean(),
    }


def generate_sample_data():
    """
    生成示例数据，用于演示和测试
    """
    np.random.seed(42)
    
    # 理财师列表
    financial_advisors = [
        ('张丽娜', 'ARK第一中心', '广州Office', 129),
        ('杨婷婷', 'ARK第一中心', '广州Office', 133),
        ('刘颖', 'ARK第一中心', '广州Office', 91),
        ('郭海曙', 'ARK第一中心', '广州Office', 92),
        ('蔡海珍', 'ARK第一中心', '广州Office', 123),
        ('陈思明', 'ARK第一中心', '广州Office', 61),
        ('张晓芳', 'ARK第一中心', '广州Office', 66),
        ('蔡振强', 'ARK第一中心', '广州Office', 70),
        ('梁丽雯', 'ARK第一中心', '广州Office', 51),
        ('陈铮', 'ARK第一中心', '广州Office', 78),
        ('麦倩雯', 'ARK第一中心', '广州Office', 45),
        ('王俐敏', 'ARK第二中心', '广州Office', 88),
        ('李婉红', 'ARK第二中心', '广州Office', 92),
        ('王虹霞', 'ARK第二中心', '广州Office', 75),
        ('梁燕', 'ARK第二中心', '广州Office', 68),
        ('欧阳杰', 'ARK第二中心', '广州Office', 55),
        ('蒋玮', 'ARK第二中心', '广州Office', 42),
        ('温美宜', 'ARK第二中心', '广州Office', 38),
        ('温秋明', 'ARK第二中心', '广州Office', 48),
        ('钟乔洪', 'ARK第二中心', '广州Office', 52),
        ('曾宝君', 'ARK第二中心', '广州Office', 35),
        ('简志豪', 'ARK第一中心', '广州Office', 28),
        ('李斯玮', 'ARK第一中心', '广州Office', 32),
        ('刘华', 'ARK第一中心', '广州Office', 25),
        ('伍雪晶', 'ARK第一中心', '广州Office', 41),
        ('薛亮', 'ARK第一中心', '广州Office', 56),
        ('朱婉明', 'ARK第一中心', '广州Office', 33),
        ('陈佳彬', 'AI+生态拓展部', '广州Office', 18),
        ('余城威', 'AI+生态拓展部', '广州Office', 15),
    ]
    
    data = []
    for name, dept, region, clients in financial_advisors:
        # 生成覆盖率（有些偏低用于测试预警）
        if name in ['蔡海珍', '陈铮']:  # 低覆盖率
            coverage = np.random.uniform(0.15, 0.35)
        elif name in ['张晓芳', '蔡振强']:  # 中等偏低
            coverage = np.random.uniform(0.45, 0.65)
        else:
            coverage = np.random.uniform(0.70, 1.0)
        
        # 高质量触达
        high_quality = coverage * np.random.uniform(0.75, 0.95)
        
        # 陪访覆盖率
        accompany = np.random.uniform(0.03, 0.15)
        
        # 活动覆盖率
        activity = np.random.uniform(0.10, 0.50)
        
        # 存续覆盖率
        survival = np.random.uniform(0.50, 0.98)
        
        # 商机数量
        opportunities = np.random.randint(1, 50)
        
        # 转化率
        conversion = np.random.uniform(0.05, 0.35)
        
        # 无出单天数
        if name in ['蔡海珍', '王虹霞']:  # 长无出单
            days = np.random.randint(35, 60)
        elif name in ['陈铮', '梁燕']:
            days = np.random.randint(20, 35)
        else:
            days = np.random.randint(0, 20)
        
        data.append({
            '理财师姓名': name,
            '片区': dept,
            '大区': region,
            '客户数': clients,
            '综合覆盖率': coverage,
            '高质量客户占比': high_quality,
            '陪访覆盖率': accompany,
            '活动覆盖率': activity,
            '存续覆盖率': survival,
            '商机数量': opportunities,
            '转化率': conversion,
            '无出单天数': days,
            '是否新人': np.random.random() < 0.1
        })
    
    return pd.DataFrame(data)


if __name__ == '__main__':
    # 测试数据处理
    print("测试生成示例数据...")
    df = generate_sample_data()
    print(df.head())
    print(f"\n数据形状: {df.shape}")
    print(f"\n季度信息: {get_quarter_info()}")
