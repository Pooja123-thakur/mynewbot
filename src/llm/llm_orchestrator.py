"""LLM orchestrator for managing language model inference."""

import os
from typing import AsyncIterator, List, Optional, Tuple

from dotenv import load_dotenv
from openai import OpenAI

from src.llm.prompt_builder import PromptBuilder
from src.models import RetrievalResult
from src.utils.config_loader import get_config_section
from src.utils.exceptions import LLMException

load_dotenv()


class LLMOrchestrator:
    """Orchestrator for LLM inference operations using Groq API."""

    def __init__(self):
        """
        Initialize the LLM orchestrator.

        Args:
            model_name: Name of the LLM model
            base_url: Groq API base URL
        """
        self.__config = get_config_section("llm")

        self.model_name = self.__config.get("model_name")

        self.client = OpenAI(
            api_key=os.environ.get("GROQ_API_KEY"),
            base_url=self.__config.get("base_url"),
        )

        self.prompt_builder = PromptBuilder()

    def send_message(self, prompt: str) -> Tuple[str, Optional[List[float]]]:
        """
        Send message to LLM and get response with logprobs.

        System instructions are set once per session.
        Only the user message changes per query.

        Args:
            prompt: User query with context

        Returns:
            Tuple of (response_text, logprobs_list)
            logprobs_list contains the logprob for each token, or None if disabled

        Raises:
            LLMException: If API call fails
        """
        messages = self.prompt_builder.build_user_conversation_messages(prompt)
        return self.send_messages(messages)

    def send_messages(self, messages: list) -> Tuple[str, Optional[List[float]]]:
        """
        Send pre-built messages to LLM and get response with logprobs.

        Use this when you have already constructed the complete message array
        (e.g., for specialized prompts like clarification).

        Args:
            messages: List of message dictionaries with 'role' and 'content'

        Returns:
            Tuple of (response_text, logprobs_list)
            logprobs_list contains the logprob for each token, or None if disabled

        Raises:
            LLMException: If API call fails
        """
        enable_logprobs = self.__config.get("enable_logprobs", False)
        try:
            # Build API call parameters
            api_params = {
                "model": self.model_name,
                "messages": messages,
                "temperature": self.__config.get("temperature"),
                "max_tokens": self.__config.get("max_tokens"),
            }

            # Add logprobs if enabled
            if enable_logprobs:
                api_params["logprobs"] = True
                api_params["top_logprobs"] = self.__config.get("logprobs_top_k", 5)

            response = self.client.chat.completions.create(**api_params)

            # Extract response text
            response_text = response.choices[0].message.content

            # Extract logprobs if available
            logprobs_list = None
            if enable_logprobs and response.choices[0].logprobs:
                # Extract the logprob value for each token
                logprobs_list = [
                    token_data.logprob
                    for token_data in response.choices[0].logprobs.content
                ]

            return response_text, logprobs_list

        except Exception as e:
            raise LLMException(f"AI API call failed: {str(e)}") from e

    async def send_message_stream(self, prompt: str) -> AsyncIterator[str]:
        """
        Send message to LLM and stream response.

        System instructions are set once per session.
        Only the user message changes per query.

        Args:
            prompt: User query with context

        Yields:
            Response text chunks

        Raises:
            LLMException: If API call fails
        """
        try:
            messages = self.prompt_builder.build_user_conversation_messages(prompt)
            stream = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=self.__config.get("temperature"),
                max_tokens=self.__config.get("max_tokens"),
                stream=True,
            )

            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            raise LLMException(f"AI API streaming failed: {str(e)}") from e
