from typing import Any, Dict, List, Optional, Text
from rasa.engine.recipes.default_recipe import DefaultV1Recipe
from rasa.engine.storage.resource import Resource
from rasa.engine.graph import GraphComponent, ExecutionContext
from rasa.shared.nlu.training_data.message import Message
from rasa.shared.nlu.constants import TEXT, TEXT_TOKENS
from rasa.nlu.tokenizers.tokenizer import Tokenizer, Token
from konlpy.tag import Okt

@DefaultV1Recipe.register(
    DefaultV1Recipe.ComponentType.MESSAGE_TOKENIZER, is_trainable=False
)
class OktTokenizer(Tokenizer, GraphComponent):
    def __init__(self, config: Dict[Text, Any]) -> None:
        self._config = config
        self.okt = Okt()
        self.prefix_separator_symbol = "_"   
        self.intent_tokenization_flag = False 

    @staticmethod
    def get_default_config() -> Dict[Text, Any]:
        return {}

    def tokenize(self, message: Message, attribute: Text) -> List[Token]:
        text = message.get(attribute)
        words = self.okt.morphs(text) 
        tokens = self._convert_words_to_tokens(text, words)
        return tokens

    def _convert_words_to_tokens(self, text: Text, words: List[Text]) -> List[Token]:
        tokens = []
        current_offset = 0

   
        if isinstance(text, list):
            text = " ".join(text)

        for word in words:
            start = text.find(word, current_offset)
            if start == -1:
                continue
            end = start + len(word)
            tokens.append(Token(word, start))
            current_offset = end

        return tokens


    def process(self, messages: List[Message]) -> List[Message]:
        for message in messages:
            tokens = self.tokenize(message, TEXT)
            message.set(TEXT_TOKENS, tokens)
        return messages
