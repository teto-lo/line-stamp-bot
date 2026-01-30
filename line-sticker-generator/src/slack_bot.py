import os
import json
import time
import threading
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
from dotenv import load_dotenv

# Import our modules
# Assuming we run this from the src directory or root with python -m src.slack_bot
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from concept_generator import ConceptGenerator
from prompt_generator import PromptGenerator
from sticker_generator import StickerGenerator
from background_remover import BackgroundRemover
from image_processor import ImageProcessor
from package_creator import PackageCreator
from video_creator import VideoCreator
from main import load_config, load_template

# Load Env
# Try loading from config/.env first, then parent
env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", ".env")
load_dotenv(env_path)

SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN")
SLACK_APP_TOKEN = os.getenv("SLACK_APP_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not (SLACK_BOT_TOKEN and SLACK_APP_TOKEN and GEMINI_API_KEY):
    print("Error: Tokens not found. Please check config/.env")
    sys.exit(1)

# Initialize App
app = App(token=SLACK_BOT_TOKEN)

# Initialize Modules
print("Initializing modules...")
config = load_config("config/config.yaml")

concept_gen = ConceptGenerator(GEMINI_API_KEY)
prompt_gen = PromptGenerator()
sticker_gen = StickerGenerator(
    model_path=config['stable_diffusion']['model_path'],
    device=config['stable_diffusion'].get('device', 'cuda')
)
bg_remover = BackgroundRemover()
img_processor = ImageProcessor()
pkg_creator = PackageCreator(GEMINI_API_KEY)
video_creator = VideoCreator()

@app.action("approve_and_generate_all")
def handle_approve(ack, body, say):
    ack()
    channel_id = body['channel']['id']
    state = get_state(channel_id)
    if 'prompts' not in state:
        say("セッション切れです。")
        return
        
    say("残り35枚を生成中... 時間がかかります(10分程度)。完了したら通知します。")
    
    def run_full():
        try:
            # Remaining prompts
            all_prompts = state['prompts']
            remaining_prompts = all_prompts[5:]
            
            raw_dir = state['raw_dir']
            processed_dir = state['processed_dir']
            ref_img = state.get('reference_image')
            
            # Generate Remaining
            sticker_gen.generate_sticker_set(remaining_prompts, raw_dir, reference_image_path=ref_img)
            sticker_gen.cleanup()
            
            # BG Remove (Process ALL files in raw_dir to be sure)
            bg_removed_dir = os.path.join(processed_dir, "bg_removed")
            bg_remover.remove_background_batch(raw_dir, bg_removed_dir)
            
            # Resize & Main/Tab
            final_dir = os.path.join(processed_dir, "final")
            img_processor.process_sticker_set(bg_removed_dir, final_dir)
            
            # Create Contact Sheet
            contact_sheet_path = os.path.join(processed_dir, "contact_sheet.png")
            img_processor.create_contact_sheet(final_dir, contact_sheet_path)
            
            # Package
            state['last_concept_title'] = state['concept']['title'] # Save for video
            state['final_dir'] = final_dir # Save for video

            metadata = pkg_creator.generate_metadata(state['concept'])
            pkg_name = f"sticker_{state['timestamp']}.zip"
            pkg_path = os.path.join(config['output']['packages_dir'], pkg_name)
            pkg_creator.create_package(final_dir, pkg_path, metadata)
            
            # Upload Contact Sheet
            if os.path.exists(contact_sheet_path):
                app.client.files_upload_v2(
                    channel=channel_id,
                    file=contact_sheet_path,
                    title="All Stickers Preview",
                    initial_comment="全40枚のプレビューです。"
                )
            
            # Upload ZIP
            app.client.files_upload_v2(
                channel=channel_id,
                file=pkg_path,
                title=pkg_name,
                initial_comment="申請用ZIPファイルです。"
            )
            
            # Video Generation Button
            blocks = [
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": "*SNS用プロモーション動画を作成しますか？* (MP4, 9:16)"}
                },
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "動画を生成する"},
                            "style": "primary",
                            "action_id": "generate_video"
                        }
                    ]
                }
            ]
            say(blocks=blocks, text="動画作成の提案")
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            say(f"エラーが発生しました: {e}")

    threading.Thread(target=run_full).start()

@app.action("generate_video")
def handle_generate_video(ack, body, say):
    ack()
    channel_id = body['channel']['id']
    state = get_state(channel_id)
    final_dir = state.get('final_dir')
    title = state.get('last_concept_title', "New Stickers")
    
    if not final_dir:
        say("生成データが見つかりません。")
        return
        
    say("プロモーション動画を作成中... (数分かかります)")
    
    def run_video():
        try:
            timestamp = state.get('timestamp', time.strftime("%Y%m%d_%H%M%S"))
            video_path = os.path.join(config['output']['processed_dir'], timestamp, "promo.mp4")
            
            output = video_creator.create_promo_video(final_dir, video_path, title)
            
            if output and os.path.exists(output):
                app.client.files_upload_v2(
                    channel=channel_id,
                    file=output,
                    title="Promo Video",
                    initial_comment="TikTok/Instagram用動画が完成しました！"
                )
            else:
                say("動画の作成に失敗しました。")
                
        except Exception as e:
            print(f"Video Error: {e}")
            say(f"動画作成エラー: {e}")

    threading.Thread(target=run_video).start()

# State Management (Simple in-memory dictionary)
# Key: channel_id, Value: dict with context
user_states = {}

def get_state(channel_id):
    if channel_id not in user_states:
        user_states[channel_id] = {}
    return user_states[channel_id]

# --- Event Listeners ---

# --- Event Listeners ---

@app.event("message")
def handle_message_events(body, logger, say):
    event = body.get("event", {})
    text = event.get("text", "")
    
    # 既存のコマンド系は維持しつつ、ボタン誘導も追加
    if "起動" in text or "start" in text:
        channel_id = event.get("channel")
        show_start_button(channel_id, say)

def show_start_button(channel_id, say):
    blocks = [
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": "新しいLINEスタンプを作りますか？"}
        },
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "スタンプ作成を開始する"},
                    "style": "primary",
                    "action_id": "open_creation_modal"
                }
            ]
        }
    ]
    # Slack SDKの仕様上、say()はblocks引数を持つ
    say(blocks=blocks, text="スタンプ作成を開始")

@app.action("open_creation_modal")
def handle_open_modal(ack, body, client):
    ack()
    trigger_id = body["trigger_id"]
    channel_id = body["channel"]["id"]
    
    # Load templates for dropdown
    templates = json.load(open("config/concepts_template.json", "r", encoding="utf-8"))
    options = []
    for t in templates:
        options.append({
            "text": {"type": "plain_text", "text": f"{t['id']}. {t['title']}"},
            "value": str(t['id'])
        })
    
    modal_view = {
        "type": "modal",
        "callback_id": "submission_creation_modal",
        "private_metadata": channel_id,
        "title": {"type": "plain_text", "text": "スタンプ作成設定"},
        "submit": {"type": "plain_text", "text": "作成開始"},
        "close": {"type": "plain_text", "text": "キャンセル"},
        "blocks": [
            {
                "type": "input",
                "block_id": "block_concept",
                "optional": True,
                "label": {"type": "plain_text", "text": "コンセプト / テーマ"},
                "element": {
                    "type": "plain_text_input",
                    "action_id": "input_concept",
                    "placeholder": {"type": "plain_text", "text": "例: 宇宙飛行士の猫"},
                    "multiline": False
                }
            },
            {
                "type": "input",
                "block_id": "block_template",
                "optional": True,
                "label": {"type": "plain_text", "text": "テンプレートから選ぶ"},
                "element": {
                    "type": "static_select",
                    "action_id": "select_template",
                    "placeholder": {"type": "plain_text", "text": "選択してください"},
                    "options": options
                }
            },
            {
                "type": "input",
                "block_id": "block_image",
                "optional": True,
                "label": {"type": "plain_text", "text": "参照画像 (画風・キャラ固定用)"},
                "element": {
                    "type": "file_input",
                    "action_id": "input_image",
                    "filetypes": ["png", "jpg", "jpeg"],
                    "max_files": 1
                }
            }
        ]
    }
    
    client.views_open(trigger_id=trigger_id, view=modal_view)

@app.view("submission_creation_modal")
def handle_modal_submission(ack, body, client, view):
    ack()
    channel_id = view["private_metadata"]
    values = view["state"]["values"]
    
    concept_text = values["block_concept"]["input_concept"]["value"]
    
    # Static select retrieval
    template_option = values["block_template"]["select_template"]["selected_option"]
    
    # File input retrieval
    image_files = values["block_image"]["input_image"]["files"]
    
    # Helper to send message
    def post_msg(text, blocks=None):
        client.chat_postMessage(channel=channel_id, text=text, blocks=blocks)

    if not concept_text and not template_option:
        # モーダルは閉じてしまったのでDM/チャンネルに通知
        post_msg("⚠️ エラー: コンセプトまたはテンプレートのどちらかは必須です。")
        return

    post_msg("✅ 設定を受け付けました！詳細を生成中...")

    def process_start():
        try:
            state = get_state(channel_id)
            
            # 1. Image Handling
            if image_files:
                file_info = image_files[0]
                url = file_info.get("url_private")
                import requests
                headers = {"Authorization": f"Bearer {SLACK_BOT_TOKEN}"}
                try:
                    r = requests.get(url, headers=headers, stream=True)
                    if r.status_code == 200:
                        temp_dir = "output/temp"
                        if not os.path.exists(temp_dir): os.makedirs(temp_dir)
                        timestamp = time.strftime("%Y%m%d_%H%M%S")
                        local_path = os.path.join(temp_dir, f"ref_{timestamp}.png")
                        with open(local_path, 'wb') as f:
                            for chunk in r.iter_content(1024):
                                f.write(chunk)
                        state['reference_image'] = local_path
                        post_msg("🖼️ 参照画像を保存しました。")
                except Exception as e:
                    print(f"Download Error: {e}")
            else:
                 if 'reference_image' in state:
                    del state['reference_image']

            # 2. Concept Logic
            concept = None
            if template_option:
                t_id = int(template_option["value"])
                concept = load_template(config, t_id)
                if concept_text:
                    concept['character']['appearance'] += f" ({concept_text})"
            elif concept_text:
                concept = concept_gen.generate_concept(genre=concept_text)
            
            # 3. Confirmation Flow
            setup_concept_flow_direct(channel_id, concept, client)

        except Exception as e:
            import traceback
            traceback.print_exc()
            post_msg(f"❌ エラーが発生しました: {e}")

    threading.Thread(target=process_start).start()

def setup_concept_flow_direct(channel_id, concept, client):
    """モーダル直後の確認フロー"""
    state = get_state(channel_id)
    state['concept'] = concept
    
    char = concept['character']
    desc = f"*タイトル:* {concept['title']}\n*キャラ:* {char['type']} ({char['appearance']})\n*スタイル:* {char['style']}"
    
    blocks = [
        {
            "type": "section", 
            "text": {"type": "mrkdwn", "text": desc}
        },
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": "この設定でサンプル(5枚)を作成しますか？"}
        },
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "サンプル作成 (5枚)"},
                    "style": "primary",
                    "action_id": "generate_test"
                },
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "再設定"},
                    "style": "danger",
                    "action_id": "open_creation_modal" 
                }
            ]
        }
    ]
    client.chat_postMessage(channel=channel_id, blocks=blocks, text="生成確認")

# Re-implement generate_test to use shared logic if needed, 
# or just keep existing logic but adapted.
# Existing handle_generate_test uses 'say'. We need to make it robust.


import re
@app.action("generate_test")
def handle_generate_test(ack, body, say):
    ack()
    channel_id = body['channel']['id']
    state = get_state(channel_id)
    concept = state.get('concept')
    
    if not concept:
        say("セッション切れです。最初からやり直してください。")
        return

    ref_img = state.get('reference_image')
    msg = "テスト生成中(5枚)..."
    if ref_img:
        msg += " (参照画像あり)"
    say(msg)
    
    def run_test():
        try:
            # Generate Prompts
            prompts = prompt_gen.generate_prompts(concept)
            state['prompts'] = prompts # Save for full generation
            test_prompts = prompts[:5]
            
            # Setup Dirs
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            state['timestamp'] = timestamp
            raw_dir = os.path.join(config['output']['raw_dir'], timestamp)
            processed_dir = os.path.join(config['output']['processed_dir'], timestamp)
            state['raw_dir'] = raw_dir
            state['processed_dir'] = processed_dir
            
            # Generate
            sticker_gen.generate_sticker_set(test_prompts, raw_dir, reference_image_path=ref_img)
            sticker_gen.cleanup()
            
            # BG Remove
            bg_removed_dir = os.path.join(processed_dir, "test_bg_removed")
            bg_remover.remove_background_batch(raw_dir, bg_removed_dir)
            
            # Resize
            final_dir = os.path.join(processed_dir, "test_final")
            img_processor.process_sticker_set(bg_removed_dir, final_dir)
            
            # Upload 5 images
            files = sorted([f for f in os.listdir(final_dir) if f.endswith('.png')])
            for f in files:
                path = os.path.join(final_dir, f)
                app.client.files_upload_v2(
                    channel=channel_id,
                    file=path,
                    title=f"Test Sticker {f}",
                    initial_comment=f"Sample: {f}"
                )
                
            # Confirmation Buttons
            blocks = [
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": "*確認:* このクオリティで残り35枚を生成しますか？"}
                },
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "承認 (残りを作成)"},
                            "style": "primary",
                            "action_id": "approve_and_generate_all"
                        },
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "再生成 (シード変更)"},
                            "action_id": "retry_test"
                        },
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "キャンセル"},
                            "style": "danger",
                            "action_id": "cancel_flow"
                        }
                    ]
                }
            ]
            say(blocks=blocks, text="テスト生成完了")
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            say(f"エラーが発生しました: {e}")

    threading.Thread(target=run_test).start()

@app.action("approve_and_generate_all")
def handle_approve(ack, body, say):
    ack()
    channel_id = body['channel']['id']
    state = get_state(channel_id)
    if 'prompts' not in state:
        say("セッション切れです。")
        return
        
    say("残り35枚を生成中... 時間がかかります(10分程度)。完了したら通知します。")
    
    def run_full():
        try:
            # Remaining prompts
            all_prompts = state['prompts']
            # Skip first 5 (already done), but we need to generate to the same dir?
            # Actually, to keep it simple and safe, we can just check if file exists in sticker_generator or just regenerate all/remaining.
            # sticker_generator doesn't check existence by default.
            # Let's generate remaining 35.
            remaining_prompts = all_prompts[5:]
            
            raw_dir = state['raw_dir']
            processed_dir = state['processed_dir']
            ref_img = state.get('reference_image')
            
            # Generate Remaining
            sticker_gen.generate_sticker_set(remaining_prompts, raw_dir, reference_image_path=ref_img)
            sticker_gen.cleanup()
            
            # BG Remove (Process ALL files in raw_dir to be sure)
            bg_removed_dir = os.path.join(processed_dir, "bg_removed")
            bg_remover.remove_background_batch(raw_dir, bg_removed_dir)
            
            # Resize & Main/Tab
            final_dir = os.path.join(processed_dir, "final")
            img_processor.process_sticker_set(bg_removed_dir, final_dir)
            
            # Create Contact Sheet (New Feature)
            contact_sheet_path = os.path.join(processed_dir, "contact_sheet.png")
            img_processor.create_contact_sheet(final_dir, contact_sheet_path)
            
            # Package
            metadata = pkg_creator.generate_metadata(state['concept'])
            pkg_name = f"sticker_{state['timestamp']}.zip"
            pkg_path = os.path.join(config['output']['packages_dir'], pkg_name)
            pkg_creator.create_package(final_dir, pkg_path, metadata)
            
            # Upload Contact Sheet
            if os.path.exists(contact_sheet_path):
                app.client.files_upload_v2(
                    channel=channel_id,
                    file=contact_sheet_path,
                    title="All Stickers Preview",
                    initial_comment="全40枚のプレビューです。"
                )
            
            # Upload ZIP
            app.client.files_upload_v2(
                channel=channel_id,
                file=pkg_path,
                title=pkg_name,
                initial_comment="申請用ZIPファイルです。"
            )
            
            say("全工程が完了しました！")
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            say(f"エラーが発生しました: {e}")

    threading.Thread(target=run_full).start()
    
@app.action("retry_test")
def handle_retry(ack, body, say):
    ack()
    # Re-run prompt generation with new seed (PromptGenerator handles random seed)
    channel_id = body['channel']['id']
    state = get_state(channel_id)
    if 'concept' not in state:
        say("エラー")
        return
    
    say("新しいシード値で再生成します...")
    # Just trigger the test flow again. PromptGenerator will pick a new random seed.
    handle_generate_test(ack, body, say)

@app.action("cancel_flow")
def handle_cancel(ack, body, say):
    ack()
    say("キャンセルしました。")
    # Clear state if needed

if __name__ == "__main__":
    # Startup Notification
    channel_id = os.getenv("SLACK_CHANNEL_ID")
    if channel_id:
        try:
            app.client.chat_postMessage(
                channel=channel_id,
                text="🤖 LINEスタンプ生成ボットが起動しました！\n`テンプレート` ボタンを表示したり、`コンセプト [テーマ]` で新しいスタンプを作りましょう！"
            )
            print(f"Startup notification sent to {channel_id}")
        except Exception as e:
            print(f"Failed to send startup notification: {e}")

    handler = SocketModeHandler(app, SLACK_APP_TOKEN)
    handler.start()
