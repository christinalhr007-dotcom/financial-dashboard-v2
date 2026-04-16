"""
报告生成模块 - 理财师前置管理数据看板V2
生成图片格式的预警报告
"""

import pandas as pd
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import io
from datetime import datetime


def create_report_image(df_alert, team_summary, quarter_info, top_n=10):
    """
    生成预警报告图片
    
    参数：
    - df_alert: 预警数据DataFrame
    - team_summary: 团队摘要信息
    - quarter_info: 季度信息
    - top_n: TOP预警人数
    
    返回：
    - PIL Image对象
    """
    # 图片尺寸
    width = 1200
    height = 1600
    
    # 创建图片
    img = Image.new('RGB', (width, height), color='white')
    draw = ImageDraw.Draw(img)
    
    # 字体设置（使用默认字体）
    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
        font_subtitle = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
        font_normal = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
        font_tiny = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
    except:
        font_title = ImageFont.load_default()
        font_subtitle = font_normal = font_small = font_tiny = font_title
    
    # 颜色
    color_dark = (30, 30, 30)
    color_gray = (100, 100, 100)
    color_red = (220, 53, 69)
    color_yellow = (255, 193, 7)
    color_green = (40, 167, 69)
    color_blue = (0, 123, 255)
    color_light_gray = (248, 249, 250)
    
    y_pos = 40
    
    # === 标题区域 ===
    # 标题背景
    draw.rectangle([(0, 0), (width, 100)], fill=color_blue)
    
    # 标题文字
    title = "理财师团队预警报告"
    draw.text((width//2 - 180, 25), title, font=font_title, fill='white')
    
    # 副标题
    date_str = datetime.now().strftime('%Y年%m月%d日')
    quarter_str = f"{quarter_info['year']}年第{quarter_info['quarter']}季度"
    draw.text((width//2 - 150, y_pos + 120), f"{quarter_str} | {date_str}", font=font_subtitle, fill=color_dark)
    
    y_pos = 180
    
    # === 团队概览区域 ===
    draw.text((50, y_pos), "📊 团队概览", font=font_subtitle, fill=color_dark)
    y_pos += 45
    
    # 概览卡片
    overview_items = [
        ("理财师人数", f"{team_summary.get('总人数', 0)}人"),
        ("季度进度", f"{quarter_info['progress']*100:.1f}%"),
        ("平均覆盖率", f"{team_summary.get('平均覆盖率', 0)*100:.1f}%"),
        ("严重预警", f"{team_summary.get('严重预警人数', 0)}人"),
        ("中度预警", f"{team_summary.get('中度预警人数', 0)}人"),
    ]
    
    card_width = 200
    card_height = 80
    card_start_x = 50
    card_y = y_pos
    
    for i, (label, value) in enumerate(overview_items):
        x = card_start_x + i * (card_width + 20)
        
        # 卡片背景
        if i == 3:  # 严重预警红色
            bg_color = (255, 235, 235)
            text_color = color_red
        elif i == 4:  # 中度预警黄色
            bg_color = (255, 251, 230)
            text_color = (200, 150, 0)
        else:
            bg_color = color_light_gray
            text_color = color_dark
        
        draw.rounded_rectangle(
            [(x, card_y), (x + card_width, card_y + card_height)],
            radius=10,
            fill=bg_color,
            outline=color_gray
        )
        
        # 标签
        draw.text((x + 10, card_y + 10), label, font=font_tiny, fill=color_gray)
        
        # 数值
        draw.text((x + 10, card_y + 35), value, font=font_normal, fill=text_color)
    
    y_pos = card_y + card_height + 50
    
    # === 预警列表区域 ===
    draw.text((50, y_pos), "⚠️ 重点预警 TOP " + str(top_n), font=font_subtitle, fill=color_dark)
    y_pos += 45
    
    # 获取TOP预警
    df_sorted = df_alert.sort_values('风险总分', ascending=False).head(top_n)
    
    # 严重预警
    severe_alerts = df_sorted[df_sorted['最高预警级别'] == '严重']
    mild_alerts = df_sorted[df_sorted['最高预警级别'] == '中度']
    
    alert_y = y_pos
    
    # 绘制预警项
    def draw_alert_item(draw, person_data, index, x, y, max_width, is_severe=True):
        """绘制单个预警项"""
        bg_color = (255, 240, 240) if is_severe else (255, 252, 235)
        border_color = color_red if is_severe else color_yellow
        alert_icon = "🔴" if is_severe else "🟡"
        
        # 背景框
        draw.rounded_rectangle(
            [(x, y), (x + max_width, y + 100)],
            radius=8,
            fill=bg_color,
            outline=border_color
        )
        
        # 序号和姓名
        name = person_data.get('理财师姓名', '未知')
        dept = person_data.get('片区', '')
        score = person_data.get('风险总分', 0)
        
        draw.text((x + 15, y + 10), f"{index}. {alert_icon} {name}", font=font_normal, fill=color_dark)
        draw.text((x + max_width - 100, y + 10), f"风险分: {score}", font=font_small, fill=border_color)
        
        # 部门
        draw.text((x + 35, y + 35), f"部门: {dept}", font=font_tiny, fill=color_gray)
        
        # 问题描述
        issues = []
        if person_data.get('触达预警级别') == '严重':
            coverage = person_data.get('综合覆盖率', 0) * 100
            behind = person_data.get('落后进度', 0) * 100
            issues.append(f"覆盖率{coverage:.0f}%，落后{behind:.0f}%")
        elif person_data.get('触达预警级别') == '中度':
            coverage = person_data.get('综合覆盖率', 0) * 100
            behind = person_data.get('落后进度', 0) * 100
            issues.append(f"覆盖率{coverage:.0f}%，落后{behind:.0f}%")
        
        if person_data.get('无出单天数'):
            days = person_data.get('无出单天数')
            if days > 30:
                issues.append(f"无出单{days}天")
        
        if person_data.get('商机预警级别') == '严重':
            opp = person_data.get('商机数量', 0)
            issues.append(f"商机{opp}个")
        
        issues_text = " | ".join(issues) if issues else "多项指标异常"
        draw.text((x + 35, y + 55), issues_text, font=font_tiny, fill=color_gray)
        
        # 建议
        suggestion = person_data.get('改进建议', '')[:50]
        draw.text((x + 35, y + 78), f"💡 {suggestion}", font=font_tiny, fill=color_blue)
        
        return y + 110
    
    # 严重预警
    if not severe_alerts.empty:
        draw.text((50, alert_y), f"🔴 严重预警 ({len(severe_alerts)}人)", font=font_normal, fill=color_red)
        alert_y += 30
        
        for i, (_, row) in enumerate(severe_alerts.iterrows(), 1):
            alert_y = draw_alert_item(draw, row, i, 50, alert_y, width - 100, is_severe=True)
            alert_y += 10
            if alert_y > height - 200:
                break
    
    # 中度预警
    if not mild_alerts.empty and alert_y < height - 200:
        remaining_space = height - alert_y - 150
        if remaining_space > 120:
            draw.text((50, alert_y), f"🟡 中度预警 ({len(mild_alerts)}人)", font=font_normal, fill=(200, 150, 0))
            alert_y += 30
            
            for i, (_, row) in enumerate(mild_alerts.iterrows(), len(severe_alerts) + 1):
                alert_y = draw_alert_item(draw, row, i, 50, alert_y, width - 100, is_severe=False)
                alert_y += 10
                if alert_y > height - 200:
                    break
    
    # === 页脚 ===
    footer_y = height - 60
    draw.line([(50, footer_y), (width - 50, footer_y)], fill=color_gray, width=1)
    draw.text((width//2 - 150, footer_y + 15), "由「理财师前置管理看板V2」自动生成", font=font_tiny, fill=color_gray)
    
    return img


def save_report(df_alert, team_summary, quarter_info, output_path, top_n=10):
    """
    保存报告图片到文件
    """
    img = create_report_image(df_alert, team_summary, quarter_info, top_n)
    img.save(output_path, 'PNG', quality=95)
    return output_path


def get_report_bytes(df_alert, team_summary, quarter_info, top_n=10):
    """
    获取报告图片的字节流（用于Streamlit下载）
    """
    img = create_report_image(df_alert, team_summary, quarter_info, top_n)
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    return buffer


if __name__ == '__main__':
    # 测试报告生成
    from data_processor import generate_sample_data
    from alert_system import AlertSystem
    from data_processor import get_quarter_info
    
    print("生成测试数据...")
    df = generate_sample_data()
    
    print("运行预警系统...")
    alert_system = AlertSystem(df)
    
    print("生成报告...")
    quarter_info = get_quarter_info()
    summary = alert_system.get_overall_summary()
    
    # 保存测试报告
    output_path = "test_report.png"
    save_report(alert_system.df, summary, quarter_info, output_path)
    print(f"报告已保存到: {output_path}")
