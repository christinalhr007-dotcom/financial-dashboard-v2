"""
预警系统模块 - 理财师前置管理数据看板V2
实现三层预警体系和综合风险评分
"""

import pandas as pd
import numpy as np
from data_processor import get_quarter_info


class AlertSystem:
    """三层预警系统"""
    
    def __init__(self, df_financial_advisors, quarter_info=None):
        """
        初始化预警系统
        
        参数：
        - df_financial_advisors: 理财师数据DataFrame
        - quarter_info: 季度信息（可选，默认自动计算）
        """
        self.df = df_financial_advisors.copy()
        self.quarter_info = quarter_info or get_quarter_info()
        
        # 计算团队平均线
        self.team_avg = self._calculate_team_averages()
        
        # 执行所有预警检测
        self._run_all_alerts()
    
    def _calculate_team_averages(self):
        """计算团队平均值（仅计算有客户数的理财师）"""
        if self.df.empty:
            return {}
        
        valid_df = self.df[self.df['客户数'] > 0]
        
        if valid_df.empty:
            return {}
        
        return {
            '综合覆盖率': valid_df['综合覆盖率'].mean(),
            '高质量客户占比': valid_df['高质量客户占比'].mean(),
            '陪访覆盖率': valid_df['陪访覆盖率'].mean(),
            '活动覆盖率': valid_df['活动覆盖率'].mean(),
            '存续覆盖率': valid_df['存续覆盖率'].mean(),
            '商机数量': valid_df['商机数量'].mean(),
            '转化率': valid_df['转化率'].mean(),
        }
    
    def _run_all_alerts(self):
        """运行所有预警检测"""
        # 第一层：触达健康度预警
        self._layer1_reach_alert()
        
        # 第二层：客户经营深度预警
        self._layer2_operation_depth_alert()
        
        # 第三层：商机健康度 + 转化成果预警
        self._layer3_opportunity_alert()
        
        # 计算综合风险评分
        self._calculate_risk_score()
        
        # 生成建议
        self._generate_suggestions()
    
    def _layer1_reach_alert(self):
        """
        第一层：触达健康度预警
        基于季度进度与实际覆盖率的差距
        """
        progress = self.quarter_info['progress']
        
        # 计算落后进度
        self.df['落后进度'] = progress - self.df['综合覆盖率']
        self.df['落后进度_pct'] = self.df['落后进度'] * 100
        
        # 预警判定
        def get_reach_level(behind):
            if behind > 0.20:  # 落后 > 20%
                return '严重'
            elif behind > 0.10:  # 落后 10-20%
                return '中度'
            else:
                return '正常'
        
        self.df['触达预警级别'] = self.df['落后进度'].apply(get_reach_level)
        
        # 触达预警分
        self.df['触达预警分'] = self.df['触达预警级别'].map({
            '严重': 30,
            '中度': 15,
            '正常': 0
        })
    
    def _layer2_operation_depth_alert(self):
        """
        第二层：客户经营深度预警
        基于与团队平均值的比较
        """
        # 存续客户覆盖率
        self._operation_alert('存续覆盖率', '存续预警级别', '存续预警分')
        
        # 高质量触达占比
        self._operation_alert('高质量客户占比', '高质量预警级别', '高质量预警分')
        
        # 活动覆盖率
        self._operation_alert('活动覆盖率', '活动预警级别', '活动预警分')
        
        # 陪访覆盖率
        self._operation_alert('陪访覆盖率', '陪访预警级别', '陪访预警分')
        
        # 汇总经营深度预警级别（取最严重）
        def get_worst_operation_level(row):
            levels = [
                row.get('存续预警级别', '正常'),
                row.get('高质量预警级别', '正常'),
                row.get('活动预警级别', '正常'),
                row.get('陪访预警级别', '正常')
            ]
            if '严重' in levels:
                return '严重'
            elif '中度' in levels:
                return '中度'
            return '正常'
        
        self.df['经营深度预警级别'] = self.df.apply(get_worst_operation_level, axis=1)
        
        # 汇总经营深度预警分（各项之和，但不超过30分）
        self.df['经营预警分'] = (
            self.df.get('存续预警分', 0).fillna(0) +
            self.df.get('高质量预警分', 0).fillna(0) +
            self.df.get('活动预警分', 0).fillna(0) +
            self.df.get('陪访预警分', 0).fillna(0)
        ).clip(upper=30)
    
    def _operation_alert(self, metric, level_col, score_col):
        """
        单项经营指标预警
        
        参数：
        - metric: 指标名称
        - level_col: 预警级别列名
        - score_col: 预警分列名
        """
        avg = self.team_avg.get(metric, 0)
        
        if avg <= 0:
            self.df[level_col] = '正常'
            self.df[score_col] = 0
            return
        
        def get_level(value):
            if pd.isna(value) or value <= 0:
                return '正常'
            # 低于平均线25%以上
            if value < avg * 0.75:
                return '严重'
            # 低于平均线10%以上
            elif value < avg * 0.90:
                return '中度'
            return '正常'
        
        self.df[level_col] = self.df[metric].apply(get_level)
        
        # 预警分：严重10分，中度10分
        self.df[score_col] = self.df[level_col].map({
            '严重': 10,
            '中度': 10,
            '正常': 0
        })
        
        # 计算与平均的差距
        self.df[f'{metric}_偏差'] = ((self.df[metric] - avg) / avg * 100).round(1)
    
    def _layer3_opportunity_alert(self):
        """
        第三层：商机健康度 + 转化成果预警
        """
        # 商机数量预警
        def get_opportunity_level(count):
            if count < 3:
                return '严重'
            return '正常'
        
        self.df['商机预警级别'] = self.df['商机数量'].apply(get_opportunity_level)
        self.df['商机预警分'] = self.df['商机预警级别'].map({
            '严重': 15,
            '正常': 0
        })
        
        # 转化率预警
        avg_conversion = self.team_avg.get('转化率', 0)
        
        def get_conversion_level(rate):
            if pd.isna(rate) or rate <= 0:
                return '正常'
            if avg_conversion > 0 and rate < avg_conversion * 0.50:
                return '严重'
            return '正常'
        
        self.df['转化预警级别'] = self.df['转化率'].apply(get_conversion_level)
        self.df['转化预警分'] = self.df['转化预警级别'].map({
            '严重': 15,
            '正常': 0
        })
        
        # 无出单天数预警
        def get_days_level(days):
            if pd.isna(days) or days is None:
                return '正常'
            if days > 30:
                return '严重'
            return '正常'
        
        self.df['无出单预警级别'] = self.df['无出单天数'].apply(get_days_level)
        self.df['无出单预警分'] = self.df['无出单预警级别'].map({
            '严重': 15,
            '正常': 0
        })
        
        # 汇总商机/转化预警级别
        def get_worst_business_level(row):
            levels = [
                row.get('商机预警级别', '正常'),
                row.get('转化预警级别', '正常'),
                row.get('无出单预警级别', '正常')
            ]
            if '严重' in levels:
                return '严重'
            elif '中度' in levels:
                return '中度'
            return '正常'
        
        self.df['商机转化预警级别'] = self.df.apply(get_worst_business_level, axis=1)
        
        # 汇总商机/转化预警分
        self.df['商机转化预警分'] = (
            self.df.get('商机预警分', 0).fillna(0) +
            self.df.get('转化预警分', 0).fillna(0) +
            self.df.get('无出单预警分', 0).fillna(0)
        ).clip(upper=45)
    
    def _calculate_risk_score(self):
        """计算综合风险评分"""
        # 总分 = 触达预警分 + 经营预警分 + 商机转化预警分
        self.df['风险总分'] = (
            self.df['触达预警分'].fillna(0) +
            self.df['经营预警分'].fillna(0) +
            self.df['商机转化预警分'].fillna(0)
        ).astype(int)
        
        # 确定最高预警级别
        def get_highest_level(row):
            levels = [
                row.get('触达预警级别', '正常'),
                row.get('经营深度预警级别', '正常'),
                row.get('商机转化预警级别', '正常')
            ]
            if '严重' in levels:
                return '严重'
            elif '中度' in levels:
                return '中度'
            return '正常'
        
        self.df['最高预警级别'] = self.df.apply(get_highest_level, axis=1)
    
    def _generate_suggestions(self):
        """生成改进建议"""
        def get_suggestion(row):
            suggestions = []
            
            # 触达建议
            if row.get('触达预警级别') == '严重':
                suggestions.append('触达严重落后，建议加强客户联系')
            elif row.get('触达预警级别') == '中度':
                suggestions.append('触达进度偏慢，建议增加触达频率')
            
            # 经营深度建议
            operation_issues = []
            if row.get('存续预警级别') == '严重':
                operation_issues.append('存续维护不足')
            if row.get('高质量预警级别') == '严重':
                operation_issues.append('触达质量待提升')
            if row.get('活动预警级别') == '严重':
                operation_issues.append('活动参与度低')
            if row.get('陪访预警级别') == '严重':
                operation_issues.append('高价值客户陪访不足')
            
            if operation_issues:
                suggestions.append('; '.join(operation_issues))
            
            # 商机/转化建议
            if row.get('商机预警级别') == '严重':
                suggestions.append('商机数量不足，建议积极拓展')
            if row.get('无出单预警级别') == '严重':
                suggestions.append('长期无出单，需重点关注并协助推进')
            elif row.get('转化预警级别') == '严重':
                suggestions.append('转化率偏低，需优化跟进策略')
            
            if not suggestions:
                return '表现良好，继续保持'
            
            return ' '.join(suggestions)
        
        self.df['改进建议'] = self.df.apply(get_suggestion, axis=1)
    
    def get_overall_summary(self):
        """获取整体预警摘要"""
        if self.df.empty:
            return {}
        
        return {
            '总人数': len(self.df),
            '严重预警人数': len(self.df[self.df['最高预警级别'] == '严重']),
            '中度预警人数': len(self.df[self.df['最高预警级别'] == '中度']),
            '正常人数': len(self.df[self.df['最高预警级别'] == '正常']),
            '平均覆盖率': self.df['综合覆盖率'].mean(),
            '平均风险分': self.df['风险总分'].mean(),
            '团队平均线': self.team_avg
        }
    
    def get_top_alerts(self, n=10):
        """获取TOP N预警列表（按风险分排序）"""
        if self.df.empty:
            return pd.DataFrame()
        
        # 按风险分降序
        df_sorted = self.df.sort_values('风险总分', ascending=False).head(n)
        
        # 选择展示列
        display_cols = [
            '理财师姓名', '片区', '客户数', '综合覆盖率', 
            '风险总分', '最高预警级别', '改进建议',
            '触达预警级别', '经营深度预警级别', '商机转化预警级别',
            '无出单天数', '商机数量', '转化率'
        ]
        
        # 只保留存在的列
        display_cols = [c for c in display_cols if c in df_sorted.columns]
        
        return df_sorted[display_cols].reset_index(drop=True)
    
    def get_alerts_by_level(self, level):
        """按预警级别筛选"""
        if level == '全部':
            return self.df
        return self.df[self.df['最高预警级别'] == level]
    
    def get_person_detail(self, name):
        """获取单人的详细预警信息"""
        person = self.df[self.df['理财师姓名'] == name]
        if person.empty:
            return None
        return person.iloc[0].to_dict()
    
    def get_radar_data(self, name):
        """获取雷达图数据（用于与团队平均对比）"""
        person = self.get_person_detail(name)
        if person is None:
            return None
        
        metrics = ['综合覆盖率', '高质量客户占比', '存续覆盖率', '活动覆盖率', '陪访覆盖率']
        
        person_values = []
        team_values = []
        labels = ['覆盖率', '高质量触达', '存续覆盖', '活动覆盖', '陪访覆盖']
        
        for metric in metrics:
            person_values.append(person.get(metric, 0) * 100)
            team_values.append(self.team_avg.get(metric, 0) * 100)
        
        return {
            'labels': labels,
            'person': person_values,
            'team': team_values
        }


def run_alert_system(df_financial_advisors):
    """
    便捷函数：运行预警系统
    
    返回包含所有预警信息的数据框
    """
    alert_system = AlertSystem(df_financial_advisors)
    return alert_system.df, alert_system.team_avg, alert_system.quarter_info


if __name__ == '__main__':
    # 测试预警系统
    from data_processor import generate_sample_data
    
    print("生成测试数据...")
    df = generate_sample_data()
    
    print("\n运行预警系统...")
    alert_system = AlertSystem(df)
    
    print("\n=== 整体摘要 ===")
    summary = alert_system.get_overall_summary()
    for key, value in summary.items():
        if key != '团队平均线':
            print(f"{key}: {value}")
    
    print("\n=== TOP 5 预警 ===")
    top_alerts = alert_system.get_top_alerts(5)
    print(top_alerts[['理财师姓名', '风险总分', '最高预警级别', '触达预警级别']].to_string())
