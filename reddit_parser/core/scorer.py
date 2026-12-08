"""B2B Customer Pain Scorer and Qualifier.

Implements keyword trigger dictionaries and leverages the Groq LLM API 
(Llama-3 model) to build a robust B2B lead generation qualifier funnel.
"""

import os
import json
import logging
from typing import List, Optional

try:
    from groq import Groq
except ImportError:
    Groq = None

logger = logging.getLogger("LocalPainScorer")


class LocalPainScorer:
    """Intelligent text scorer evaluating B2B client pain points using triggers and Groq LLM."""

    def __init__(self, api_key: Optional[str] = None):
        """Initialize the Scorer with Groq client if key is available.

        Args:
            api_key (str, optional): Groq API key.
        """
        self._api_key = api_key or os.getenv("GROQ_API_KEY")
        self._client = None
        if self._api_key:
            if Groq is not None:
                try:
                    self._client = Groq(api_key=self._api_key)
                    logger.info("Groq API client successfully initialized for AI validation.")
                except Exception as e:
                    logger.error("Failed to initialize Groq client: %s", e)
            else:
                logger.warning("Groq library is not installed. AI validation will be disabled.")
        else:
            logger.warning("GROQ_API_KEY is not set in environment. AI validation will be disabled.")

        # Step 2: Broad funnels triggers (wasting routine detection)
        self._triggers = [
            "manual", "spreadsheet", "hours", "wasting time", "automate", 
            "bottleneck", "tired of", "data entry", "workflow", "software", 
            "nightmare", "tedious", "excel", "crm", "zapier"
        ]

    def _ai_validate_intent(self, text: str) -> bool:
        """Call Groq API (LLM Llama-3) to qualify operational B2B pain point context.

        Args:
            text (str): Reddit post text.

        Returns:
            bool: True if post is validated as target B2B pain point, else False.
        """
        if not self._client:
            logger.warning("Groq client not available. Skipping AI validation (defaulting to True).")
            return True

        system_prompt = (
            "You are a B2B Lead Generation Qualifier. Read the following Reddit post. "
            "Does the author have a business or operational problem/bottleneck that can be solved by IT automation, custom software, SaaS, or bots?\n"
            "Rule 1: If they are promoting their own software/tool, return FALSE.\n"
            "Rule 2: If the problem is purely physical (e.g., shipping physical containers, damaged goods), return FALSE.\n"
            "Rule 3: If it's a genuine operational pain, return TRUE.\n"
            "Respond ONLY with a JSON object in this format: {\"is_target\": true/false, \"reason\": \"brief explanation\"}."
        )

        try:
            # Using llama-3.3-70b-versatile or llama3-70b-8192
            completion = self._client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": text}
                ],
                response_format={"type": "json_object"},
                temperature=0.0
            )

            response_content = completion.choices[0].message.content
            logger.debug("Groq raw response: %s", response_content)
            
            data = json.loads(response_content)
            is_target = data.get("is_target", False)
            reason = data.get("reason", "No reason provided")
            logger.info("AI Validation Result: %s | Reason: %s", is_target, reason)
            return is_target

        except Exception as e:
            logger.error("Error during Groq AI validation: %s", e)
            # Default to True on API error to avoid false negatives in funnel
            return True

    def analyze_text(self, text: str) -> int:
        """Calculate B2B customer pain score based on keyword triggers and AI verification.

        Args:
            text (str): Input text (title and content combined).

        Returns:
            int: Calculated pain score.
        """
        if not text:
            return 0

        text_lower = text.lower()
        score = 0

        # Step 4: Check keyword triggers first (Free filter)
        matched_trigger = False
        for trigger in self._triggers:
            count = text_lower.count(trigger)
            if count > 0:
                score += 10 * count
                matched_trigger = True
                logger.debug("Matched broad trigger '%s' (%d times) -> added %d points", trigger, count, 10 * count)

        # If trigger is found, perform deep AI validation (Groq)
        if matched_trigger and score > 0:
            is_target = self._ai_validate_intent(text)
            if not is_target:
                logger.info("AI Qualifier rejected post. Hard-zeroing pain score.")
                return 0
            else:
                logger.info("AI Qualifier approved post! Adding +50 'AI Verified' bonus.")
                score += 50

        return score
