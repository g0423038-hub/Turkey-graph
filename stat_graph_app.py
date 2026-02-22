import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from statsmodels.stats.multicomp import pairwise_tukeyhsd
import io

st.set_page_config(page_title="多重比較＆グラフ作成ツール", layout="wide")

st.title("多重比較＆グラフ作成ツール")
st.markdown("データの列名を変更し、テーブルに直接値を入力（またはExcelからコピペ）してください。")

# --- 🔒 安全なダミーデータに変更 ---
default_data = pd.DataFrame({
    "サンプル名": ["A", "A", "A", "B", "B", "B", "A", "A", "A", "B", "B", "B"],
    "処理条件": ["条件X", "条件X", "条件X", "条件X", "条件X", "条件X", "条件Y", "条件Y", "条件Y", "条件Y", "条件Y", "条件Y"],
    "測定値": [100, 105, 98, 40, 45, 42, 5, 8, 4, 95, 98, 92]
})

st.subheader("📝 データ入力テーブル")

col_cols = st.columns(len(default_data.columns))
new_cols = []
for i, col_name in enumerate(default_data.columns):
    with col_cols[i]:
        new_col = st.text_input(f"列 {i+1} の名前", value=col_name)
        new_cols.append(new_col)

default_data.columns = new_cols

edited_df = st.data_editor(default_data, num_rows="dynamic", use_container_width=True)

st.markdown("---")

st.subheader("⚙️ グラフと検定の設定")

font_choice = st.radio("グラフのフォント", ["Arial (英語・論文用)", "Meiryo (日本語用)"], horizontal=True)
if "Arial" in font_choice:
    plt.rcParams['font.family'] = 'Arial'
else:
    plt.rcParams['font.family'] = 'Meiryo'

col1, col2, col3 = st.columns(3)
with col1:
    x_col = st.selectbox("X軸にする列（群など）", edited_df.columns, index=0)
with col2:
    hue_col = st.selectbox("色分けする列（任意）", ["なし"] + list(edited_df.columns), index=1)
with col3:
    y_col = st.selectbox("Y軸にする列（計測値）", edited_df.columns, index=2)

# --- 🎨 色と斜線のカスタム設定UI ---
st.markdown("#### 🎨 グラフのデザイン設定 (色・斜線)")
style_col = hue_col if hue_col != "なし" else x_col
style_categories = edited_df[style_col].dropna().unique()

color_dict = {}
hatch_dict = {}

hatch_options = {
    "なし": "", "斜線 (//)": "//", "逆斜線 (\\\\)": "\\\\", 
    "クロス (xx)": "xx", "縦線 (||)": "||", "横線 (--)": "--", "ドット (..)": ".."
}
default_colors = ['#FFFFFF', '#CCCCCC', '#777777', '#333333', '#000000']

num_cols = min(4, len(style_categories))
style_ui_cols = st.columns(num_cols)

for i, cat in enumerate(style_categories):
    with style_ui_cols[i % num_cols]:
        st.markdown(f"**{cat}**")
        def_col = default_colors[i % len(default_colors)]
        color_dict[cat] = st.color_picker(f"色設定", value=def_col, key=f"color_{cat}")
        hatch_label = st.selectbox(f"模様設定", list(hatch_options.keys()), key=f"hatch_{cat}")
        hatch_dict[cat] = hatch_options[hatch_label]

# 詳細設定
st.markdown("#### 詳細設定")
col_set1, col_set2 = st.columns(2)
with col_set1:
    y_max_val = st.number_input("Y軸の最大値（未入力・0の場合は自動調整）", value=0.0, step=10.0)
with col_set2:
    st.write("") 
    st.write("")
    show_significance = st.checkbox("グラフに有意差のブラケットとマーク(*, **, ***)を表示する", value=True)

if st.button("解析＆グラフ作成を実行"):
    
    st.subheader("📊 統計解析結果 (Tukey HSD)")
    
    if hue_col != "なし":
        edited_df['Group'] = edited_df[x_col].astype(str) + "_" + edited_df[hue_col].astype(str)
        group_col = 'Group'
    else:
        group_col = x_col

    try:
        tukey_result = pairwise_tukeyhsd(endog=edited_df[y_col], groups=edited_df[group_col], alpha=0.05)
        tukey_df = pd.DataFrame(data=tukey_result._results_table.data[1:], columns=tukey_result._results_table.data[0])
        
        def format_pval(p):
            if p < 0.001:
                return "< 0.001"
            else:
                return f"{p:.3f}"
        
        if 'p-adj' in tukey_df.columns:
            tukey_df['p-adj (表記)'] = tukey_df['p-adj'].apply(format_pval)
            
        tukey_df['有意差'] = tukey_df['reject'].apply(lambda x: 'あり' if x else 'なし')
        display_cols = ['group1', 'group2', 'meandiff', 'p-adj (表記)', 'p-adj', 'lower', 'upper', '有意差']
        display_cols = [c for c in display_cols if c in tukey_df.columns]
        
        st.dataframe(tukey_df[display_cols], use_container_width=True)
        
    except Exception as e:
        st.error(f"統計解析中にエラーが発生しました: {e}")

    st.subheader("📈 グラフ")
    fig, ax = plt.subplots(figsize=(8, 6))
    
    x_order = list(edited_df[x_col].unique())
    hue_order = list(edited_df[hue_col].unique()) if hue_col != "なし" else None

    if hue_col != "なし":
        sns.barplot(data=edited_df, x=x_col, y=y_col, hue=hue_col, 
                    order=x_order, hue_order=hue_order, palette=color_dict, 
                    errorbar='sd', capsize=0.1, 
                    err_kws={'linewidth': 1.5}, edgecolor='black', linewidth=1.5, ax=ax)
        
        patch_idx = 0
        for h in hue_order:
            hatch = hatch_dict[h]
            for _ in range(len(x_order)):
                if patch_idx < len(ax.patches):
                    ax.patches[patch_idx].set_hatch(hatch)
                patch_idx += 1
                
        handles, labels = ax.get_legend_handles_labels()
        for i, h in enumerate(hue_order):
            if i < len(handles):
                handles[i].set_hatch(hatch_dict[h])
                handles[i].set_edgecolor('black')
        plt.legend(handles, labels, bbox_to_anchor=(1.05, 1), loc='upper left', frameon=False)

    else:
        sns.barplot(data=edited_df, x=x_col, y=y_col, 
                    order=x_order, palette=color_dict, 
                    errorbar='sd', capsize=0.1, 
                    err_kws={'linewidth': 1.5}, edgecolor='black', linewidth=1.5, ax=ax)
        
        for i, x_val in enumerate(x_order):
            if i < len(ax.patches):
                ax.patches[i].set_hatch(hatch_dict[x_val])

    ax.set_xlabel(x_col, fontsize=14)
    ax.set_ylabel(y_col, fontsize=14)
    ax.tick_params(axis='both', which='major', labelsize=12, direction='in', width=1.5, length=6)
    
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_linewidth(1.5)

    if show_significance:
        try:
            sig_df = tukey_df[tukey_df['reject'] == True]
            if not sig_df.empty:
                bar_centers = [p.get_x() + p.get_width() / 2. for p in ax.patches if p.get_height() >= 0]
                
                if hue_col != "なし":
                    group_names = [f"{x}_{h}" for h in hue_order for x in x_order]
                else:
                    group_names = list(x_order)
                
                coord_map = dict(zip(group_names, bar_centers))
                
                current_y = edited_df[y_col].max() * 1.15
                y_step = edited_df[y_col].max() * 0.08
                
                for idx, row in sig_df.iterrows():
                    g1, g2 = row['group1'], row['group2']
                    if g1 in coord_map and g2 in coord_map:
                        x1, x2 = coord_map[g1], coord_map[g2]
                        
                        p_val = row['p-adj']
                        if p_val < 0.001:
                            marks = "***"
                        elif p_val < 0.01:
                            marks = "**"
                        else:
                            marks = "*"
                        
                        ax.plot([x1, x1, x2, x2], [current_y, current_y+y_step*0.2, current_y+y_step*0.2, current_y], lw=1.5, color='black')
                        ax.text((x1+x2)/2, current_y+y_step*0.2, marks, ha='center', va='bottom', color='black', fontsize=14)
                        current_y += y_step 
                
                if y_max_val == 0.0:
                    ax.set_ylim(top=current_y + y_step)
        except Exception as e:
            st.warning(f"有意差マークの描画時にエラーが発生しました: {e}")

    if y_max_val > 0.0:
        ax.set_ylim(top=y_max_val)

    st.pyplot(fig)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches='tight', dpi=300)
    st.download_button(
        label="グラフを画像(PNG)としてダウンロード",
        data=buf.getvalue(),
        file_name="bar_chart_final.png",
        mime="image/png"
    )