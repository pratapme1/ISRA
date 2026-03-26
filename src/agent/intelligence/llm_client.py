import os
import json
import urllib.request
import urllib.error

class LLMIntrospectionClient:
    """
    Introspection Client designed to wire the deterministic Safety Engine decisions into an LLM.
    Outputs human-readable forensics justifying the internal mathematical policy restrictions.
    """
    def __init__(self):
        # We natively override to the provided OpenRouter API key
        self.api_key = os.environ.get("ISRA_LLM_API_KEY", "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")
        self.endpoint = "https://openrouter.ai/api/v1/chat/completions"
        
    def generate_reasoning(self, artifact_name: str, install_type: str, risk_level: str, decision: str) -> str:
        """Produces a human-readable AI forensic summary explaining the engine's deterministic decision."""
        
        prompt = f"Analyze the safety of a software artifact found on an Ubuntu Linux system. Target: '{artifact_name}'. Installation Type: '{install_type}'. Calculated Risk Threat: '{risk_level}'. Deterministic Removal Decision: '{decision}'. In 2-3 sentences, briefly explain to the user why this decision was reached and if it is safe to remove. Start your response immediately with the analysis."

        payload = {
            "model": "openai/gpt-4o-mini",
            "messages": [
                {"role": "system", "content": "You are ISRA, an elite Linux forensic AI. Write short, extremely professional, technically accurate system security intelligence reports in a calm, authoritative CLI-agent tone."},
                {"role": "user", "content": prompt}
            ]
        }
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8000/", 
            "X-Title": "Linux ISRA Execution Engine" 
        }
        
        try:
            req = urllib.request.Request(self.endpoint, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=8) as response:
                result = json.loads(response.read().decode("utf-8"))
                reply = result["choices"][0]["message"]["content"]
                return f"[OpenRouter AI Node]: {reply.strip()}"
        except Exception as e:
            # Fallback to simulated semantics if OpenRouter is ratelimited or times out
            if decision == "auto_safe":
                 return f"[Fallback Logic]: '{artifact_name}' ({install_type}) exhibits a {risk_level} threat profile. Authorized for instantaneous native destruction."
            elif decision == "requires_approval":
                 return f"[Fallback Logic]: '{artifact_name}' ({install_type}) has a {risk_level} threat profile. Structural integration requires manual verification before deploying."
            elif decision == "protected":
                 return f"[Fallback Logic]: CRITICAL WARNING. '{artifact_name}' ({install_type}) is OS-protected. Destruction locked."
            else:
                 return f"[Fallback Logic]: Threat signature for '{artifact_name}' ({install_type}) is ambiguous. Proceed with caution."
