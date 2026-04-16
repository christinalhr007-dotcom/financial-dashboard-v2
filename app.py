"""
理财师前置管理数据看板V2 - 主程序
从"结果管理"转向"过程管理"，通过三层预警体系提前发现问题
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import plotly.figure_factory as ff
from datetime import datetime, timedelta
import io
import os
import sys

# 导入自定义模块
from data_processor import (
    load_touch_data, load_order_data, load_business_opportunity_data,
    merge_all_data, get_quarter_info, generate_sample_data
)
from alert_system import AlertSystem, run_alert_system
from report_generator import save_report, get_report_bytes

# 页面配置
st.set_page_config(
    page_title="理财师前置管理看板V2",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 自定义样式
st.markdown("""
<style>
    /* 主标题样式 */
    .main-header {
        font-size: 2rem;
        font-weight: bold;
        color: #0c4128;
        padding: 1rem 0;
    }
    
    /* 预警卡片样式 */
    .alert-card-severe {
        background-color: #fff5f5;
        border-left: 4px solid #dc3545;
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 4px;
    }
    
    .alert-card-mild {
        background-color: #fffbeb;
        border-left: 4px solid #ffc107;
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 4px;
    }
    
    .alert-card-normal {
        background-color: #f0fdf4;
        border-left: 4px solid #28a745;
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 4px;
    }
    
    /* 指标卡片 */
    .metric-card {
        background-color: #f8f9fa;
        border-radius: 8px;
        padding: 1rem;
        text-align: center;
    }
    
    .metric-value {
        font-size: 2rem;
        font-weight: bold;
        color: #0c4128;
    }
    
    .metric-label {
        font-size: 0.9rem;
        color: #6c757d;
    }
    
    /* 风险分样式 */
    .risk-high {
        color: #dc3545;
        font-weight: bold;
    }
    
    .risk-medium {
        color: #ffc107;
        font-weight: bold;
    }
    
    .risk-low {
        color: #28a745;
        font-weight: bold;
    }
    
    /* 隐藏默认侧边栏 */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    
    /* 表格样式优化 */
    .dataframe th {
        background-color: #0c4128 !important;
        color: white !important;
    }
    
    /* 全宽布局 */
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        max-width: 100%;
    }
</style>
""", unsafe_allow_html=True)


# ============================================
# 初始化状态
# ============================================

def init_session_state():
    """初始化会话状态"""
    if 'data_loaded' not in st.session_state:
        st.session_state.data_loaded = False
    if 'df_financial' not in st.session_state:
        st.session_state.df_financial = None
    if 'df_alert' not in st.session_state:
        st.session_state.df_alert = None
    if 'team_avg' not in st.session_state:
        st.session_state.team_avg = None
    if 'quarter_info' not in st.session_state:
        st.session_state.quarter_info = None
    if 'use_sample_data' not in st.session_state:
        st.session_state.use_sample_data = False


def load_and_process_data(touch_file=None, order_file=None, opp_file=None, use_sample=False):
    """加载并处理数据"""
    if use_sample:
        # 使用示例数据
        df = generate_sample_data()
        st.session_state.use_sample_data = True
    else:
        # 加载真实数据
        if touch_file is None or order_file is None:
            st.error("请上传所需的数据文件")
            return False
        
        # 加载数据
        df_touch = load_touch_data(touch_file)
        df_order = load_order_data(order_file)
        
        if opp_file is not None:
            df_opp = load_business_opportunity_data(opp_file)
        else:
            df_opp = pd.DataFrame()
        
        if df_touch.empty:
            st.error("客户触达统计数据加载失败")
            return False
        
        # 合并数据
        df = merge_all_data(df_touch, df_order, df_opp)
        st.session_state.use_sample_data = False
    
    if df.empty:
        st.error("数据处理后为空，请检查数据格式")
        return False
    
    # 运行预警系统
    alert_system = AlertSystem(df)
    
    # 保存到会话状态
    st.session_state.df_financial = df
    st.session_state.df_alert = alert_system.df
    st.session_state.team_avg = alert_system.team_avg
    st.session_state.quarter_info = alert_system.quarter_info
    st.session_state.alert_system = alert_system
    st.session_state.data_loaded = True
    
    return True


# ============================================
# 页面组件
# ============================================

def render_header():
    """渲染页面头部"""
    quarter_info = st.session_state.quarter_info or get_quarter_info()
    
    col1, col2, col3 = st.columns([3, 1, 1])
    
    with col1:
        st.markdown('<p class="main-header">📊 理财师前置管理看板 V2</p>', unsafe_allow_html=True)
    
    with col2:
        quarter_str = f"{quarter_info['year']}年Q{quarter_info['quarter']}"
        progress_pct = quarter_info['progress'] * 100
        st.metric("季度", quarter_str)
    
    with col3:
        st.metric("季度进度", f"{progress_pct:.1f}%")
    
    st.divider()


def render_overview_cards():
    """渲染概览卡片"""
    if not st.session_state.data_loaded:
        return
    
    summary = st.session_state.alert_system.get_overall_summary()
    
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric("理财师人数", f"{summary.get('总人数', 0)}人")
    
    with col2:
        avg_coverage = summary.get('平均覆盖率', 0) * 100
        st.metric("平均覆盖率", f"{avg_coverage:.1f}%")
    
    with col3:
        severe_count = summary.get('严重预警人数', 0)
        st.metric("严重预警", f"{severe_count}人", delta_color="inverse")
    
    with col4:
        mild_count = summary.get('中度预警人数', 0)
        st.metric("中度预警", f"{mild_count}人", delta_color="off")
    
    with col5:
        avg_risk = summary.get('平均风险分', 0)
        st.metric("平均风险分", f"{avg_risk:.0f}")


def render_top_alerts_preview():
    """渲染TOP预警预览（首页用）"""
    if not st.session_state.data_loaded:
        return
    
    st.markdown("### ⚠️ 重点预警 TOP 5")
    
    top_alerts = st.session_state.alert_system.get_top_alerts(5)
    
    if top_alerts.empty:
        st.info("暂无预警数据")
        return
    
    for idx, row in top_alerts.iterrows():
        level = row.get('最高预警级别', '正常')
        
        if level == '严重':
            card_class = "alert-card-severe"
            icon = "🔴"
        elif level == '中度':
            card_class = "alert-card-mild"
            icon = "🟡"
        else:
            card_class = "alert-card-normal"
            icon = "✅"
        
        name = row.get('理财师姓名', '未知')
        dept = row.get('片区', '')
        score = row.get('风险总分', 0)
        coverage = row.get('综合覆盖率', 0) * 100
        behind = row.get('落后进度', 0) * 100
        days = row.get('无出单天数', None)
        
        # 构建问题描述
        issues = []
        if row.get('触达预警级别') in ['严重', '中度']:
            issues.append(f"覆盖率{coverage:.0f}%")
            if behind > 0:
                issues.append(f"落后{behind:.0f}%")
        if days and days > 0:
            issues.append(f"无出单{days}天")
        if row.get('商机预警级别') == '严重':
            issues.append(f"商机{row.get('商机数量', 0)}个")
        
        issues_str = " | ".join(issues) if issues else "多项指标异常"
        
        st.markdown(f"""
        <div class="{card_class}">
            <strong>{icon} {name}</strong> ({dept}) &nbsp;|&nbsp; 
            风险分: <span class="{'risk-high' if level=='严重' else 'risk-medium'}">{score}</span> &nbsp;|&nbsp;
            {issues_str}
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("[查看全部预警 →](/预警中心)")


def render_alert_center():
    """渲染预警中心页面"""
    st.markdown("## ⚠️ 预警中心")
    
    if not st.session_state.data_loaded:
        st.warning("请先在首页加载数据")
        return
    
    # 筛选控件
    col1, col2, col3 = st.columns([1, 1, 2])
    
    with col1:
        level_filter = st.selectbox(
            "预警级别",
            ["全部", "严重", "中度", "正常"]
        )
    
    with col2:
        sort_by = st.selectbox(
            "排序方式",
            ["风险分高→低", "风险分低→高", "姓名"]
        )
    
    with col3:
        search_name = st.text_input("搜索理财师", placeholder="输入姓名搜索...")
    
    # 筛选数据
    df = st.session_state.df_alert.copy()
    
    if level_filter != "全部":
        df = df[df['最高预警级别'] == level_filter]
    
    if search_name:
        df = df[df['理财师姓名'].str.contains(search_name, na=False)]
    
    # 排序
    if sort_by == "风险分高→低":
        df = df.sort_values('风险总分', ascending=False)
    elif sort_by == "风险分低→高":
        df = df.sort_values('风险总分', ascending=True)
    else:
        df = df.sort_values('理财师姓名')
    
    # 显示统计
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("总人数", len(df))
    with col2:
        severe = len(df[df['最高预警级别'] == '严重'])
        st.metric("🔴 严重", severe)
    with col3:
        mild = len(df[df['最高预警级别'] == '中度'])
        st.metric("🟡 中度", mild)
    with col4:
        normal = len(df[df['最高预警级别'] == '正常'])
        st.metric("✅ 正常", normal)
    
    st.divider()
    
    # 预警列表
    for idx, row in df.iterrows():
        level = row.get('最高预警级别', '正常')
        
        if level == '严重':
            border_color = "#dc3545"
            bg_color = "#fff5f5"
        elif level == '中度':
            border_color = "#ffc107"
            bg_color = "#fffbeb"
        else:
            border_color = "#28a745"
            bg_color = "#f0fdf4"
        
        with st.container():
            col1, col2 = st.columns([4, 1])
            
            with col1:
                # 基本信息
                name = row.get('理财师姓名', '未知')
                dept = row.get('片区', '')
                score = row.get('风险总分', 0)
                
                st.markdown(f"""
                <div style="
                    background-color: {bg_color};
                    border-left: 4px solid {border_color};
                    padding: 1rem;
                    margin: 0.5rem 0;
                    border-radius: 4px;
                ">
                    <h4>{name} <small>({dept})</small> — 风险分: {score}</h4>
                    <p><strong>问题详情：</strong></p>
                """, unsafe_allow_html=True)
                
                # 触达预警
                if row.get('触达预警级别') in ['严重', '中度']:
                    coverage = row.get('综合覆盖率', 0) * 100
                    behind = row.get('落后进度', 0) * 100
                    st.markdown(f"- 📊 **触达健康度**: 覆盖率{coverage:.1f}%，落后季度进度{behind:.1f}%")
                
                # 经营深度预警
                operation_issues = []
                if row.get('存续预警级别') == '严重':
                    operation_issues.append(f"存续覆盖{int(row.get('存续覆盖率', 0)*100)}%")
                if row.get('高质量预警级别') == '严重':
                    operation_issues.append(f"高质量触达{int(row.get('高质量客户占比', 0)*100)}%")
                if row.get('活动预警级别') == '严重':
                    operation_issues.append(f"活动覆盖{int(row.get('活动覆盖率', 0)*100)}%")
                if row.get('陪访预警级别') == '严重':
                    operation_issues.append(f"陪访覆盖{int(row.get('陪访覆盖率', 0)*100)}%")
                
                if operation_issues:
                    st.markdown(f"- 📋 **客户经营**: {' | '.join(operation_issues)}")
                
                # 商机/转化预警
                business_issues = []
                if row.get('商机预警级别') == '严重':
                    business_issues.append(f"商机{row.get('商机数量', 0)}个")
                if row.get('无出单天数') and row.get('无出单天数') > 30:
                    business_issues.append(f"无出单{int(row.get('无出单天数'))}天")
                if row.get('转化预警级别') == '严重':
                    business_issues.append(f"转化率{int(row.get('转化率', 0)*100)}%")
                
                if business_issues:
                    st.markdown(f"- 🎯 **商机转化**: {' | '.join(business_issues)}")
                
                # 建议
                suggestion = row.get('改进建议', '')
                if suggestion:
                    st.markdown(f"<p style='color:#0d6efd;'>💡 <em>{suggestion}</em></p>", unsafe_allow_html=True)
                
                st.markdown("</div>", unsafe_allow_html=True)
            
            with col2:
                # 快捷操作
                if st.button(f"详细诊断", key=f"diag_{name}"):
                    st.session_state.selected_person = name
                    st.session_state.current_page = "人员诊断"
                    st.rerun()


def render_person_diagnosis():
    """渲染人员诊断页面"""
    st.markdown("## 👤 人员诊断")
    
    if not st.session_state.data_loaded:
        st.warning("请先在首页加载数据")
        return
    
    # 选择理财师
    persons = st.session_state.df_alert['理财师姓名'].tolist()
    
    col1, col2 = st.columns([1, 3])
    
    with col1:
        selected = st.selectbox("选择理财师", persons, index=0)
    
    # 获取数据
    person_data = st.session_state.alert_system.get_person_detail(selected)
    
    if person_data is None:
        st.error("未找到该理财师的数据")
        return
    
    # 基本信息卡片
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric("姓名", person_data.get('理财师姓名', ''))
    with col2:
        st.metric("部门", person_data.get('片区', ''))
    with col3:
        st.metric("客户数", int(person_data.get('客户数', 0)))
    with col4:
        level = person_data.get('最高预警级别', '正常')
        level_icon = "🔴" if level == '严重' else "🟡" if level == '中度' else "✅"
        st.metric("预警级别", f"{level_icon} {level}")
    with col5:
        score = person_data.get('风险总分', 0)
        st.metric("风险分", score)
    
    st.divider()
    
    # 三层指标概览
    st.markdown("### 📊 三层指标概览")
    
    # 第一层：触达健康度
    coverage = person_data.get('综合覆盖率', 0) * 100
    progress = st.session_state.quarter_info['progress'] * 100
    behind = person_data.get('落后进度', 0) * 100
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("#### 第一层：触达健康度")
        reach_level = person_data.get('触达预警级别', '正常')
        reach_icon = "🔴" if reach_level == '严重' else "🟡" if reach_level == '中度' else "✅"
        st.markdown(f"""
        - 综合覆盖率: **{coverage:.1f}%**
        - 季度进度: **{progress:.1f}%**
        - 落后: **{behind:.1f}%**
        - 预警: {reach_icon} {reach_level}
        """)
    
    # 第二层：客户经营深度
    with col2:
        st.markdown("#### 第二层：客户经营深度")
        team_avg = st.session_state.team_avg
        
        metrics_html = []
        for metric, label in [
            ('高质量客户占比', '高质量触达'),
            ('存续覆盖率', '存续覆盖'),
            ('活动覆盖率', '活动覆盖'),
            ('陪访覆盖率', '陪访覆盖')
        ]:
            value = person_data.get(metric, 0) * 100
            avg_value = team_avg.get(metric, 0) * 100
            level = person_data.get(f'{metric.replace("覆盖率", "").replace("占比", "")}预警级别', '正常')
            if '存续' in metric:
                level = person_data.get('存续预警级别', '正常')
            elif '高质量' in metric:
                level = person_data.get('高质量预警级别', '正常')
            elif '活动' in metric:
                level = person_data.get('活动预警级别', '正常')
            elif '陪访' in metric:
                level = person_data.get('陪访预警级别', '正常')
            
            icon = "🔴" if level == '严重' else "🟡" if level == '中度' else "✅"
            metrics_html.append(f"- {label}: **{value:.1f}%** (平均{avg_value:.1f}%) {icon}")
        
        st.markdown("\n".join(metrics_html))
    
    # 第三层：商机与转化
    with col3:
        st.markdown("#### 第三层：商机与转化")
        
        opp_level = person_data.get('商机预警级别', '正常')
        opp_icon = "🔴" if opp_level == '严重' else "✅"
        
        conv_level = person_data.get('转化预警级别', '正常')
        conv_icon = "🔴" if conv_level == '严重' else "✅"
        
        days = person_data.get('无出单天数', 0)
        days_level = person_data.get('无出单预警级别', '正常')
        days_icon = "🔴" if days_level == '严重' else "✅"
        
        conv_rate = person_data.get('转化率', 0) * 100
        avg_conv = team_avg.get('转化率', 0) * 100
        
        st.markdown(f"""
        - 商机数量: **{int(person_data.get('商机数量', 0))}个** {opp_icon}
        - 无出单天数: **{int(days) if days else 0}天** {days_icon}
        - 转化率: **{conv_rate:.1f}%** (平均{avg_conv:.1f}%) {conv_icon}
        """)
    
    st.divider()
    
    # 雷达图对比
    st.markdown("### 🎯 与团队平均对比")
    
    radar_data = st.session_state.alert_system.get_radar_data(selected)
    
    if radar_data:
        fig = go.Figure()
        
        # 个人数据
        fig.add_trace(go.Scatterpolar(
            r=radar_data['person'] + [radar_data['person'][0]],
            theta=radar_data['labels'] + [radar_data['labels'][0]],
            fill='toself',
            fillcolor='rgba(13, 110, 253, 0.2)',
            line=dict(color='#0d6efd', width=2),
            name='个人'
        ))
        
        # 团队平均
        fig.add_trace(go.Scatterpolar(
            r=radar_data['team'] + [radar_data['team'][0]],
            theta=radar_data['labels'] + [radar_data['labels'][0]],
            fill='toself',
            fillcolor='rgba(108, 117, 125, 0.2)',
            line=dict(color='#6c757d', width=2, dash='dash'),
            name='团队平均'
        ))
        
        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, 100]
                )
            ),
            showlegend=True,
            height=400,
            width=500
        )
        
        st.plotly_chart(fig, use_container_width=True)
    
    st.divider()
    
    # 诊断结论
    st.markdown("### 💡 诊断结论")
    
    suggestion = person_data.get('改进建议', '')
    level = person_data.get('最高预警级别', '正常')
    
    if level == '严重':
        st.error(f"**该理财师存在严重问题，需要立即介入支持。**\n\n{suggestion}")
    elif level == '中度':
        st.warning(f"**该理财师存在中度预警，建议关注并协助改进。**\n\n{suggestion}")
    else:
        st.success(f"**该理财师表现良好。**\n\n{suggestion}")


def render_report_page():
    """渲染报告导出页面"""
    st.markdown("## 📤 导出报告")
    
    if not st.session_state.data_loaded:
        st.warning("请先在首页加载数据")
        return
    
    st.markdown("""
    点击下方按钮生成并下载预警报告图片。
    报告包含：团队概览 + TOP预警 + 改进建议。
    """)
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        top_n = st.selectbox("导出TOP预警人数", [5, 10, 15, 20], index=1)
    
    with col3:
        st.write("")  # 占位
    
    if st.button("🔄 生成报告图片", type="primary", use_container_width=True):
        with st.spinner("正在生成报告..."):
            try:
                buffer = get_report_bytes(
                    st.session_state.df_alert,
                    st.session_state.alert_system.get_overall_summary(),
                    st.session_state.quarter_info,
                    top_n
                )
                
                # 生成文件名
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"理财师预警报告_{timestamp}.png"
                
                st.success("报告生成成功！")
                
                # 下载按钮
                st.download_button(
                    label=f"📥 下载报告 ({filename})",
                    data=buffer.getvalue(),
                    file_name=filename,
                    mime="image/png",
                    use_container_width=True
                )
                
                # 预览
                st.markdown("### 📄 报告预览")
                st.image(buffer.getvalue(), use_container_width=True)
                
            except Exception as e:
                st.error(f"报告生成失败: {str(e)}")


def render_data_upload():
    """渲染数据上传组件"""
    st.markdown("### 📂 数据上传")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        touch_file = st.file_uploader(
            "客户触达统计",
            type=['xlsx'],
            help="上传客户触达统计数据"
        )
    
    with col2:
        order_file = st.file_uploader(
            "出单业绩",
            type=['xlsx'],
            help="上传出单业绩数据"
        )
    
    with col3:
        opp_file = st.file_uploader(
            "商机线索汇总（可选）",
            type=['xlsx'],
            help="上传商机线索汇总数据"
        )
    
    # 加载按钮
    col1, col2, col3 = st.columns([1, 1, 2])
    
    with col1:
        load_real = st.button("📊 加载数据", type="primary", use_container_width=True)
    
    with col2:
        use_sample = st.button("📋 使用示例数据", use_container_width=True)
    
    if load_real:
        if touch_file is None or order_file is None:
            st.error("请至少上传客户触达统计和出单业绩两个文件")
        else:
            with st.spinner("正在加载和处理数据..."):
                success = load_and_process_data(touch_file, order_file, opp_file, use_sample=False)
                if success:
                    st.success("数据加载成功！")
                    st.rerun()
    
    if use_sample:
        with st.spinner("正在加载示例数据..."):
            success = load_and_process_data(use_sample=True)
            if success:
                st.success("示例数据加载成功！")
                st.rerun()


def render_sidebar():
    """渲染侧边栏"""
    with st.sidebar:
        st.markdown("### 📊 理财师管理看板")
        
        # 导航
        pages = {
            "🏠 首页仪表盘": "首页",
            "⚠️ 预警中心": "预警中心",
            "👤 人员诊断": "人员诊断",
            "📤 导出报告": "导出报告"
        }
        
        if 'current_page' not in st.session_state:
            st.session_state.current_page = "首页"
        
        selected_page = st.radio("导航", list(pages.keys()))
        st.session_state.current_page = pages[selected_page]
        
        st.divider()
        
        # 数据上传区域
        render_data_upload()
        
        st.divider()
        
        # 当前数据状态
        if st.session_state.data_loaded:
            st.success("✅ 数据已加载")
            if st.session_state.use_sample_data:
                st.info("📋 使用示例数据")
            else:
                st.info("📊 使用真实数据")
            
            if st.button("🔄 重新加载"):
                st.session_state.data_loaded = False
                st.rerun()
        else:
            st.warning("⚠️ 请先加载数据")


# ============================================
# 主程序
# ============================================

def main():
    """主函数"""
    init_session_state()
    render_sidebar()
    
    # 根据当前页面渲染
    if st.session_state.current_page == "首页":
        st.markdown("# 🏠 首页仪表盘")
        render_header()
        render_overview_cards()
        
        if st.session_state.data_loaded:
            render_top_alerts_preview()
        else:
            st.info("👈 请在左侧上传数据或使用示例数据进行演示")
    
    elif st.session_state.current_page == "预警中心":
        render_alert_center()
    
    elif st.session_state.current_page == "人员诊断":
        render_person_diagnosis()
    
    elif st.session_state.current_page == "导出报告":
        render_report_page()


if __name__ == "__main__":
    main()
