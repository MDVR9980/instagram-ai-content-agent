import os
import json
import base64
import requests
from openai import OpenAI
from dotenv import load_dotenv
from search_tool import web_search, scrape_page_content

# Load environment variables
load_dotenv()

# Safely fetch the Nvidia API Key from environment
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY")

client = OpenAI(
    base_url="https://integrate.api.nvidia.com/v1",
    api_key=NVIDIA_API_KEY
)


def generate_image_nvidia(prompt: str, output_path: str = "post_image.png") -> str:
    """
    Generate an image using Stable Diffusion 3.5 Large via NVIDIA NIM API.
    If the primary endpoint fails, falls back to SDXL.
    """
    print(f"🎨 Art Director: Generating visual prompt: '{prompt[:60]}...'")
    
    # Primary API Endpoint (Stable Diffusion 3.5 Large)
    invoke_url = "https://ai.api.nvidia.com/v1/genai/stabilityai/stable-diffusion-3-large"
    headers = {
        "Authorization": f"Bearer {NVIDIA_API_KEY}",
        "Accept": "application/json",
    }
    payload = {
        "prompt": prompt,
        "cfg_scale": 5,
        "aspect_ratio": "1:1",
        "mode": "text-to-image"
    }
    
    response = requests.post(invoke_url, headers=headers, json=payload)
    
    # Error fallback to Stable Diffusion XL if primary fails
    if response.status_code != 200:
        print("⚠️ SD 3.5 Large failed. Trying fallback to SDXL...")
        fallback_url = "https://ai.api.nvidia.com/v1/genai/stabilityai/stable-diffusion-xl"
        fallback_payload = {
            "text_prompts": [{"text": prompt, "weight": 1.0}],
            "cfg_scale": 7,
            "steps": 30,
            "seed": 0
        }
        response = requests.post(fallback_url, headers=headers, json=fallback_payload)
        
    response.raise_for_status()
    response_data = response.json()
    
    # Safely extract base64 string from NVIDIA response object
    base64_data = None
    if "image" in response_data:
        base64_data = response_data["image"]
    elif "artifacts" in response_data:
        base64_data = response_data["artifacts"][0]["base64"]
        
    if not base64_data:
        raise ValueError("No image data found in NVIDIA API response.")
        
    # Decode and save the image
    img_data = base64.b64decode(base64_data)
    with open(output_path, "wb") as f:
        f.write(img_data)
        
    return output_path


# Define tools list for our Agent (RE-ADDED to prevent NameError)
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
            "description": "Read the full text content of a specific webpage.",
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
    creates an English prompt for the visualizer, and generates the image.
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
                "Step 2: Act as a Writer. Create a high-engagement Instagram post in Persian. "
                "Structure it exactly with:\n"
                "- Slide 1: A massive clickbaity Hook (Title) in Persian.\n"
                "- Slides 2-4: 3 short, easy-to-read, and practical value-bullets in Persian.\n"
                "- Caption: An engaging Persian caption with spaced paragraphs, CTA, and hot hashtags.\n"
                "Step 3: Act as an Art Director. Generate a highly detailed, professional, and photorealistic "
                "English prompt for Stable Diffusion that visually represents the core of this news. "
                "Output the final prompt in a clear tag: [ART_PROMPT: <english prompt here>]."
            )
        },
        {"role": "user", "content": "پژوهش را آغاز کن و جدیدترین و جذاب‌ترین خبر هوش مصنوعی در سال ۲۰۲۶ را برای پست اینستاگرام آماده کن."}
    ]
    
    log("🚀 AI Instagram Agent initialized...")
    
    art_prompt = "A futuristic cinematic visualization of artificial intelligence technology, ultra detailed, 8k resolution"
    final_text = ""
    
    for step in range(5):
        log(f"🤔 Step {step + 1}: Reasoning and searching...")
        
        response = client.chat.completions.create(
            model="mistralai/mistral-large-3-675b-instruct-2512",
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
                function_args = json.loads(tool_call.function.arguments)
                
                log(f"🛠️ Tool call: [{function_name}] -> {function_args}")
                
                if function_name == "web_search":
                    tool_output = web_search(query=function_args.get("query"))
                elif function_name == "scrape_page_content":
                    tool_output = scrape_page_content(url=function_args.get("url"))
                else:
                    tool_output = "Tool not found."
                
                messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": json.dumps(tool_output, ensure_ascii=False)
                })
        else:
            final_text = response_message.content
            log("✨ Text draft ready! Extracting Art Director prompt...")
            
            # Extract the Stable Diffusion prompt written by Mistral
            if "[ART_PROMPT:" in final_text:
                try:
                    art_prompt = final_text.split("[ART_PROMPT:")[1].split("]")[0].strip()
                    final_text = final_text.split("[ART_PROMPT:")[0].strip()
                except Exception:
                    pass
            break
            
    # Generate the visual using NVIDIA NIM SDXL/SD3.5 GPU servers
    log("🎨 Generating the photorealistic Instagram visual...")
    image_file = generate_image_nvidia(prompt=art_prompt, output_path="instagram_draft.png")
    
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