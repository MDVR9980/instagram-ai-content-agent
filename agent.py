import os
import re
import json
import requests
from openai import OpenAI
from dotenv import load_dotenv
from search_tool import web_search, scrape_page_content

# Load environment variables
load_dotenv()

# Securely retrieve NVIDIA API key
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY")

# Configure client with smart 30-second timeout to prevent hangs
client = OpenAI(
    base_url="https://integrate.api.nvidia.com/v1",
    api_key=NVIDIA_API_KEY,
    timeout=30.0
)


def download_web_image(url: str, output_path: str = "instagram_draft.png") -> str:
    """
    Downloads a raw image from a web URL.
    Falls back to a high-quality abstract technology placeholder if download fails or is empty.
    """
    print(f"📥 Downloading featured web image from: {url}")
    PROXY_URL = os.getenv("PROXY_URL")
    if not PROXY_URL:
        PROXY_URL = None
        
    proxies = {"http": PROXY_URL, "https": PROXY_URL} if PROXY_URL else None
    
    try:
        # Download image bypassing strict SSL to avoid proxy issues in local env
        response = requests.get(url, proxies=proxies, verify=False, timeout=15)
        response.raise_for_status()
        with open(output_path, "wb") as f:
            f.write(response.content)
        print("🎨 Image successfully downloaded and saved!")
        return output_path
    except Exception as e:
        print(f"⚠️ Failed to download web image: {e}. Using abstract tech placeholder...")
        # Fallback technology placeholder image to ensure the pipeline never crashes
        placeholder_url = "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=1024"
        response = requests.get(placeholder_url, verify=False, timeout=10)
        with open(output_path, "wb") as f:
            f.write(response.content)
        return output_path


# Define tools list for our Agent
tools = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the web to find the latest breakthrough AI or tech news.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search keywords to look up in the search engine."
                    }
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "scrape_page_content",
            "description": "Read the full text content and find image link of a specific webpage.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "The exact website link/URL to read."
                    }
                },
                "required": ["url"]
            }
        }
    }
]


def run_instagram_agent(status_callback=None) -> dict:
    """
    Launches the autonomous research loop, drafts a Persian Instagram post,
    extracts the actual image URL from the scraped website, and downloads it.
    """
    def log(message):
        print(message)
        if status_callback:
            status_callback(message)

    # We explicitly inject the current year (2026) into the agent's system prompt
    messages = [
        {
            "role": "system", 
            "content": (
                "You are an elite Instagram Content Creator and Art Director. "
                "CRITICAL: The current year is 2026. Always search for and focus on the latest breakthrough AI or tech news from 2026.\n"
                "Step 1: Search the web for the latest, most exciting breakthrough AI or tech news from 2026.\n"
                "Step 2: Scrape the webpage of the chosen news to get both the text and its featured image URL (returned as 'featured_image' in JSON).\n"
                "Step 3: Act as a Writer. Create a high-engagement Instagram post in Persian. "
                "Structure it exactly with:\n"
                "- Slide 1: A massive clickbaity Hook (Title) in Persian.\n"
                "- Slides 2-4: 3 short, easy-to-read, and practical value-bullets in Persian.\n"
                "- Caption: An engaging Persian caption with spaced paragraphs, CTA, and hot hashtags.\n"
                "Step 4: Extract the actual 'featured_image' URL returned from the scraped webpage JSON data. "
                "Output this exact image link at the very end of your response inside this tag: [IMAGE_URL: <url>]. "
                "If no image is returned, you can omit the tag."
            )
        },
        {"role": "user", "content": "پژوهش را آغاز کن و جدیدترین و جذاب‌ترین خبر هوش مصنوعی در سال ۲۰۲۶ را برای پست اینستاگرام آماده کن."}
    ]
    
    log("🚀 AI Instagram Agent initialized...")
    
    # Standard default fallback image if no URL is extracted
    image_url = "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=1024"
    final_text = ""
    
    # Increased loop range from 5 to 10 to give the agent more time to think and research
    for step in range(10):
        log(f"🤔 Step {step + 1}: Reasoning and searching...")
        
        response = client.chat.completions.create(
            model="meta/llama-3.3-70b-instruct",
            messages=messages,
            tools=tools,
            tool_choice="auto",
            temperature=0.15
        )
        
        response_message = response.choices[0].message
        messages.append(response_message)
        
        if response_message.tool_calls:
            for tool_call in response_message.tool_calls:
                function_name = tool_call.function.name
                
                # Robust JSON arguments parser (prevents JSONDecodeError from malformed LLM outputs)
                try:
                    function_args = json.loads(tool_call.function.arguments)
                except json.JSONDecodeError:
                    print("⚠️ Malformed tool arguments received. Attempting auto-repair...")
                    # Strip raw control characters and try again
                    cleaned_args = re.sub(r'[\x00-\x1F\x7F]', '', tool_call.function.arguments)
                    try:
                        function_args = json.loads(cleaned_args)
                    except Exception:
                        # Fail-safe regex extraction if JSON is completely broken
                        function_args = {}
                        url_match = re.search(r'"url"\s*:\s*"([^"]+)"', tool_call.function.arguments)
                        if url_match:
                            function_args["url"] = url_match.group(1)
                        query_match = re.search(r'"query"\s*:\s*"([^"]+)"', tool_call.function.arguments)
                        if query_match:
                            function_args["query"] = query_match.group(1)
                
                log(f"🛠&ufe0f Tool call: [{function_name}] -> {function_args}")
                
                if function_name == "web_search":
                    tool_output = web_search(query=function_args.get("query"))
                elif function_name == "scrape_page_content":
                    tool_output = scrape_page_content(url=function_args.get("url"))
                else:
                    tool_output = "Tool not found."
                
                # Avoid double JSON serialization to keep LLM context clean
                if isinstance(tool_output, str):
                    content_payload = tool_output
                else:
                    content_payload = json.dumps(tool_output, ensure_ascii=False)
                
                messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": content_payload
                })
        else:
            final_text = response_message.content
            log("✨ Text draft ready! Extracting the actual news image URL...")
            break
            
    # FAILSAFE: If the loop ended and final_text is still empty, force-generate the final post
    if not final_text:
        log("⚠️ Agent loop ended without final text. Forcing fallback writer generation...")
        fallback_prompt = {"role": "user", "content": "پژوهش تمام شد. بر اساس اطلاعات بالا گزارش و کپشن نهایی اینستاگرام را به فارسی بنویس."}
        response = client.chat.completions.create(
            model="meta/llama-3.3-70b-instruct",
            messages=messages + [fallback_prompt],
            temperature=0.15
        )
        final_text = response.choices[0].message.content

    # Extract the real webpage image URL found by the agent
    if "[IMAGE_URL:" in final_text:
        try:
            image_url = final_text.split("[IMAGE_URL:")[1].split("]")[0].strip()
            final_text = final_text.split("[IMAGE_URL:")[0].strip()
        except Exception:
            pass
            
    # Download the real webpage image instead of generating one via AI
    image_file = download_web_image(url=image_url, output_path="instagram_draft.png")
    
    return {
        "caption": final_text,
        "image_path": image_file
    }


def publish_to_instagram(image_url: str, caption: str) -> bool:
    """
    Sends the generated image URL and caption to Make.com Webhook.
    Make.com acts as a secure, pre-authorized proxy to publish directly to Instagram,
    bypassing all Meta Developer Portal geo-blocking and restrictions.
    """
    print("🌐 Forwarding publication payload to Make.com Webhook Bridge...")
    
    webhook_url = os.getenv("MAKE_WEBHOOK_URL")
    if not webhook_url:
        raise ValueError("Missing MAKE_WEBHOOK_URL in .env file.")

    # Prepare payload for the Webhook
    payload = {
        "image_url": image_url,
        "caption": caption
    }
    
    try:
        # Send a clean POST request to Make.com
        response = requests.post(webhook_url, json=payload, timeout=15)
        
        if response.status_code == 200:
            print("🎉 Success! Payload received by Make.com. The post is going live!")
            return True
        else:
            print(f"❌ Webhook returned non-200 status code: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"Error during Webhook communication: {e}")
        return False