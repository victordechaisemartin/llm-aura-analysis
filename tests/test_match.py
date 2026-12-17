from collect.match import match_labs


def test_grok_as_verb_lowercase_is_not_xai():
    assert match_labs("I was trying to grok something complex") == set()


def test_gemini_constellation_matches_google_matcher_overrecalls():
    # Spec §2: matcher over-recalls; the labelling model marks relevant=False.
    assert match_labs("The Gemini constellation is visible tonight") == {"google"}


def test_gemini_exchange_matches_google_matcher_overrecalls():
    assert match_labs("I buy BTC on the Gemini exchange") == {"google"}


def test_person_called_claude_matches_anthropic_matcher_overrecalls():
    assert match_labs("My friend Claude moved to Paris last year") == {"anthropic"}


def test_opus_audio_codec_alone_is_not_anthropic():
    assert match_labs("WebRTC uses the Opus codec for low-latency audio") == set()


def test_google_maps_alone_is_not_google():
    assert match_labs("Google Maps gave me the wrong directions again") == set()


def test_comment_naming_two_labs():
    text = "I prefer Claude for writing and ChatGPT for code"
    assert match_labs(text) == {"anthropic", "openai"}
