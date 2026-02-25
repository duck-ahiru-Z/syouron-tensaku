import streamlit as st
import google.generativeai as genai
import json
import random
import time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

st.set_page_config(page_title="受験生向け 小論文添削", layout="wide")

st.markdown("""
<style>
    .loading-overlay {
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background-color: rgba(255, 255, 255, 0.95);
        z-index: 99999;
        display: flex;
        flex-direction: column;
        justify_content: center;
        align-items: center;
        text-align: center;
        padding: 20px;
    }
    .trivia-box {
        max-width: 600px;
        padding: 2rem;
        border-radius: 15px;
        background: #f8f9fa;
        box-shadow: 0 4px 15px rgba(0,0,0,0.1);
        border: 2px solid #e9ecef;
    }
    .trivia-title {
        font-size: 1.5rem;
        color: #ff4b4b;
        font-weight: bold;
        margin-bottom: 1rem;
    }
    .trivia-content {
        font-size: 1.8rem;
        color: #333;
        font-weight: bold;
        line-height: 1.6;
    }
    .loading-spinner {
        margin-top: 2rem;
        font-size: 1.2rem;
        color: #666;
    }
    @media (max-width: 600px) {
        .trivia-content {
            font-size: 1.4rem;
        }
    }
</style>
""", unsafe_allow_html=True)

st.title("受験生向け 小論文添削システム")

TRIVIA_LIST = [
    "💡 小論文の基本は「序論・本論・結論」の3段落、または「課題提示・意見提示・展開・結び」の4段落構成が王道！",
    "💡 文末は必ず「だ・である」調に統一しよう。「です・ます」が混ざると減点対象になります。",
    "💡 「思う」の多用はNG！「～と考える」「～ではないだろうか」など、客観的で説得力のある表現を心がけましょう。",
    "💡 具体例は自分の体験談でも良いですが、社会問題や歴史的事実を交えるとより説得力が増します。",
    "💡 接続詞を正しく使おう。「しかし」で逆接、「また」で並立、「したがって」で順接。論理の流れが明確になります。",
    "💡 主語と述語のねじれに注意！一文を短く切ることで、ねじれを防ぐことができます。",
    "💡 漢字の誤字脱字はもったいない減点。見直しの時間を必ず5分は残すようにしましょう。",
    "💡 テーマに対して「賛成か反対か」を明確にすることが、説得力のある小論文の第一歩です。",
    "🧠 エビングハウスの忘却曲線：人間は1日経つと74%忘れる。知識のインプットは定期的に復習しよう。",
    "🧠 ポモドーロ・テクニック：25分勉強＋5分休憩が、人間の集中力の限界に最適。"
]

try:
    api_key = st.secrets["GOOGLE_API_KEY"]
    genai.configure(api_key=api_key)
except FileNotFoundError:
    st.error("設定ファイル (.streamlit/secrets.toml) が見つかりません。")
    st.stop()
except KeyError:
    st.error("Secretsに 'GOOGLE_API_KEY' が設定されていません。")
    st.stop()

with st.sidebar:
    st.header("⚙️ システム設定")
    
    st.subheader("あひる選択")
    model_choice = st.radio(
        "使用するモデルを選んでください",
        ["はいぱーあひる", "のーまるあひる"],
        index=0
    )
    
    model_map = {
        "はいぱーあひる": "models/gemini-2.5-pro",
        "のーまるあひる": "models/gemini-2.0-flash"
    }
    selected_model_name = model_map[model_choice]

    st.divider()
    
    st.subheader("📝 採点設定")
    difficulty = st.select_slider(
        "採点基準の厳しさ",
        options=["やさしめ", "ちゅうくらい", "厳しめ"],
        value="ちゅうくらい"
    )
    max_score = st.number_input("この問題の配点", min_value=10, max_value=200, value=100, step=10)


def get_gemini_response_sync(prompt, model_name):
    try:
        model = genai.GenerativeModel(model_name)
        response = model.generate_content(
            prompt,
            generation_config={"response_mime_type": "application/json"}
        )
        return response.text
    except Exception as e:
        return f"ERROR: {e}"

def image_to_text(image, model_name):
    try:
        model = genai.GenerativeModel(model_name)
        prompt = "この画像に書かれている文字をすべて読み取って、テキストとして出力してください。"
        response = model.generate_content([prompt, image])
        return response.text.strip()
    except Exception as e:
        st.error(f"画像読み取りエラー: {e}")
        return ""

def generate_essay_grading_prompt(theme_text, student_text, difficulty, max_score):
    strictness_instruction = ""
    if difficulty == "やさしめ":
        strictness_instruction = "受験生を励ますために、多少の論理の飛躍は許容し、独自の視点や書こうとする意欲を積極的に評価してください。"
    elif difficulty == "ちゅうくらい":
        strictness_instruction = "標準的な大学入試の基準で、論理性、構成、表現の正確さを客観的に採点してください。"
    elif difficulty == "厳しめ":
        strictness_instruction = "難関大学レベルの非常に厳しい基準で採点し、テーマに対する深い考察不足、論理の破綻、表記ゆれなどを容赦なく減点してください。"

    prompt = f"""
    あなたはプロの予備校講師（小論文担当）です。以下の「テーマ・課題」に対する「生徒の小論文」を採点・添削してください。
    【重要】出力は純粋なJSONデータのみにしてください。

    【設定】
    - 配点: 全体で {max_score} 点満点
    - 難易度設定: {difficulty} ({strictness_instruction})

    【テーマ・課題文】
    {theme_text}

    【生徒の小論文】
    {student_text}

    【採点基準（配点比率の目安）】
    以下の3つの観点から、合計が {max_score} 点になるように採点してください。
    
    1. 論理性・内容（約50%）
       - 課題（テーマ）に対して正面から答えているか。
       - 主張が一貫しており、それを裏付ける理由や具体例に説得力があるか。
       - 独りよがりな意見ではなく、客観的な視点が含まれているか。

    2. 構成力（約30%）
       - 「序論（問題提起・主張）→本論（理由・具体例）→結論（まとめ）」の構成が明確か。
       - 段落分けが適切に行われているか。
       - 接続詞が正しく使われ、文と文、段落と段落の繋がりがスムーズか。

    3. 表現・表記・文法（約20%）
       - 小論文にふさわしい文末表現（「だ・である」調）で統一されているか。（「です・ます」調は減点）
       - 誤字脱字、文法の誤り、不適切な口語表現（話し言葉）がないか。
       - 一文が長すぎず、主語と述語のねじれがないか。

    【出力JSONキー構成】
    {{
        "total_score": 整数 ({max_score}点以下の合計点),
        "breakdown": {{
            "logical_score": 整数 (論理性・内容の点数),
            "structure_score": 整数 (構成力の点数),
            "expression_score": 整数 (表現・表記の点数)
        }},
        "corrected_text": "文法や表現の誤りを修正した小論文（構成や主張は生徒のものを活かすこと）",
        "correction_html": "HTML差分文字列 (生徒の解答をベースに、不適切な表現や誤字を <span style='color:red; text-decoration:line-through'>削除</span> <span style='color:green; font-weight:bold'>修正・追加</span> で表現)",
        "feedback": "全体の講評（良かった点、論理展開の甘い部分、今後の学習アドバイスなど）",
        "improvement_points": ["改善点リスト（具体的に直すべきポイントを3〜5つ程度）"],
        "model_structure": "模範的な構成案（序論：〜、本論：〜、結論：〜 のような箇条書きのアウトライン。長文の模範解答ではなく構成のヒントを示すこと）"
    }}
    """
    return prompt


col1, col2 = st.columns(2)

with col1:
    st.subheader("📝 テーマ・課題文")
    input_method_prob = st.radio("入力方法", ["テキスト", "カメラ/画像"], key="prob_radio", horizontal=True)
    
    problem_text = ""
    if input_method_prob == "テキスト":
        problem_text = st.text_area("テーマを入力", height=200, placeholder="例：AI技術の発展が社会に与える影響について、あなたの考えを800字以内で述べなさい。")
    else:
        uploaded_prob = st.file_uploader("課題画像をアップロード", type=["jpg", "png"], key="prob_img")
        if uploaded_prob:
            image = Image.open(uploaded_prob)
            st.image(image, caption="画像を確認", use_container_width=True)
            if st.button("文字を読み取る", key="ocr_prob"):
                with st.spinner(f"読み取り中..."):
                    extracted = image_to_text(image, selected_model_name)
                    st.session_state["ocr_prob_text"] = extracted
        problem_text = st.text_area("読み取ったテキスト", value=st.session_state.get("ocr_prob_text", ""), height=200)

with col2:
    st.subheader("✍️ 生徒の小論文")
    input_method_ans = st.radio("入力方法", ["テキスト", "カメラ/画像"], key="ans_radio", horizontal=True)
    
    student_text = ""
    if input_method_ans == "テキスト":
        student_text = st.text_area("小論文を入力", height=200, placeholder="例：近年、AI技術の進歩は目覚ましく、私たちの生活を便利にしている。私は、AIの発展は社会に良い影響を与えるものだと考える。なぜなら...")
    else:
        uploaded_ans = st.file_uploader("小論文画像をアップロード", type=["jpg", "png"], key="ans_img")
        if uploaded_ans:
            image = Image.open(uploaded_ans)
            st.image(image, caption="画像を確認", use_container_width=True)
            if st.button("文字を読み取る", key="ocr_ans"):
                with st.spinner(f"読み取り中..."):
                    extracted = image_to_text(image, selected_model_name)
                    st.session_state["ocr_ans_text"] = extracted
        student_text = st.text_area("読み取ったテキスト", value=st.session_state.get("ocr_ans_text", ""), height=200)

st.divider()

if st.button(f"💯 採点スタート ({model_choice})", type="primary", use_container_width=True):
    if not problem_text or not student_text:
        st.warning("テーマ・課題文と小論文の両方を入力してください。")
    else:
        prompt = generate_essay_grading_prompt(problem_text, student_text, difficulty, max_score)
        
        overlay_placeholder = st.empty()
        executor = ThreadPoolExecutor()
        future = executor.submit(get_gemini_response_sync, prompt, selected_model_name)
        
        start_time = time.time()
        last_switch_time = 0
        current_trivia = random.choice(TRIVIA_LIST)
        
        while not future.done():
            current_time = time.time()
            elapsed = current_time - start_time
            
            if current_time - last_switch_time > 10:
                current_trivia = random.choice(TRIVIA_LIST)
                last_switch_time = current_time
            
            html_content = f"""
            <div class="loading-overlay">
                <div class="trivia-box">
                    <div class="trivia-title">あひる先生の豆知識タイム</div>
                    <div class="trivia-content">{current_trivia}</div>
                </div>
                <div class="loading-spinner">
                    <br>採点中... {int(elapsed)}秒経過<br>
                    {model_choice} が添削中...
                </div>
            </div>
            """
            overlay_placeholder.markdown(html_content, unsafe_allow_html=True)
            time.sleep(0.1)
        
        result_json_str = future.result()
        overlay_placeholder.empty()

        if result_json_str and not result_json_str.startswith("ERROR"):
            try:
                json_str = result_json_str.strip()
                if json_str.startswith("```json"):
                    json_str = json_str[7:]
                if json_str.endswith("```"):
                    json_str = json_str[:-3]
                
                data = json.loads(json_str)

                st.success("採点完了！")
                
                score_col1, score_col2 = st.columns([1, 2])
                with score_col1:
                    st.metric(label="獲得スコア", value=f"{data['total_score']} / {max_score}")
                
                with score_col2:
                    bd = data['breakdown']
                    st.write("📊 **項目別評価**")
                    
                    logic_max = round(max_score * 0.5)
                    structure_max = round(max_score * 0.3)
                    expression_max = max_score - logic_max - structure_max
                    
                    safe_logic = min(bd['logical_score'], logic_max)
                    safe_structure = min(bd['structure_score'], structure_max)
                    safe_expr = min(bd['expression_score'], expression_max)
                    
                    st.progress(safe_logic / logic_max if logic_max > 0 else 0, text=f"論理性・内容: {bd['logical_score']} / {logic_max}")
                    st.progress(safe_structure / structure_max if structure_max > 0 else 0, text=f"構成力: {bd['structure_score']} / {structure_max}")
                    st.progress(safe_expr / expression_max if expression_max > 0 else 0, text=f"表現・表記・文法: {bd['expression_score']} / {expression_max}")

                st.divider()

                st.subheader("🔍 添削結果")
                st.markdown(f"<div style='font-size:18px; line-height:1.6; padding:15px; background-color:#f0f2f6; border-radius:10px;'>{data['correction_html']}</div>", unsafe_allow_html=True)
                st.caption("赤字取り消し線：不適切な表現・誤字 / 緑字太字：正しい表現への修正・追加")

                st.subheader("あひるアドバイス")
                st.info(data['feedback'])
                
                with st.expander("詳細な改善ポイントを見る", expanded=True):
                    for point in data['improvement_points']:
                        st.write(f"- {point}")

                st.subheader("✨ 模範的な構成案")
                st.code(data['model_structure'], language='text')

            except json.JSONDecodeError:
                st.error("データの解析に失敗しました。")
                st.text(result_json_str)
        else:
            st.error(f"エラーが発生しました: {result_json_str}")