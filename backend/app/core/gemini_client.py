from google import genai
from google.genai import types, errors
from app.config import settings
import httpx

# Create a single client instance reused across all requests
client = genai.Client(
    api_key=settings.GEMINI_API_KEY
)

class GeminiError(Exception):
    """Custom exception for Gemini API errors."""
    def __init__(self, message: str, status_code: int = 502):
        self.message = message
        self.status_code = status_code
        super().__init__(message)

status_messages = {
    400: "The request to the AI service was invalid. Try shortening or rephrasing your input.",
    401: "AI service authentication failed. Please check the server API key configuration.",
    403: "Access to the AI service was denied. Please check API key permissions or billing.",
    404: "The configured AI model is currently unavailable.",
    429: "Too many requests right now (rate limit or quota reached). Please wait a moment and try again.",
    500: "The AI service encountered an internal error. Please try again shortly.",
    503: "The AI model is currently experiencing high demand. Please try again in a few moments.",
    504: "The AI service took too long to respond. Please try again.",
}

def readable_error(err: Exception) -> GeminiError:
    if isinstance(err, errors.APIError):
        code = err.code or 502
        message = status_messages.get(code)

        if not message:
            message = err.message or "The AI service returned an unexpected error. Please try again."

        return GeminiError(message, status_code=code)

    if isinstance(err, httpx.TimeoutException):
        return GeminiError(
            "The connection to the AI service timed out. Please try again.",
            status_code=504,
        )

    if isinstance(err, httpx.RequestError):
        return GeminiError(
            "Could not reach the AI service due to a network error. Please try again.",
            status_code=503,
        )

    return GeminiError(
        "An unexpected error occurred while communicating with the AI service.",
        status_code=500,
    )

def get_embeddings(text: str) -> list[float]:
    """
    Convert a string of text into a vector (list of numbers).
    This vector mathematically represents the meaning of the text.
    Similar texts will have vectors close to each other in space.
    Used for: embedding document chunks
    """

    result = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT")
    )


    if not result.embeddings:
        raise RuntimeError(f"Gemini embedding API returned no embeddings. Full result: {result}")

    values = result.embeddings[0].values
    if values is None:
        raise RuntimeError(f"Gemini embedding returned None values. Full result: {result}")

    return values

def get_query_embeddings(text:str) -> list[float]:
    """
    Same as above but with task_type='retrieval_query'.
    Gemini uses slightly different embeddings for queries vs documents
    to improve retrieval accuracy — always use this for user questions.
    """

    result = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY")
    )


    if not result.embeddings:
        raise RuntimeError(f"Gemini embedding API returned no embeddings. Full result: {result}")

    values = result.embeddings[0].values
    if values is None:
        raise RuntimeError(f"Gemini embedding returned None values. Full result: {result}")

    return values

def stream_chat(prompt: str):
    """
    Send a prompt to Gemini 3.5 Flash and get back a streaming response.
    Instead of waiting for the full answer, it yields text tokens one by one
    — this is what makes the AI response appear word-by-word on the frontend.
    """
    try:
        response = client.models.generate_content_stream(
                model="gemini-3.5-flash-lite",
                contents=prompt,
            )
        
        for chunk in response:
            if chunk.text:
                yield chunk.text

    except (errors.APIError, httpx.HTTPError) as err:
        raise readable_error(err) from err

    

