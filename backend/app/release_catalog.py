"""Trusted receipts from the four local productions. Export folders are data, not policy."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Release:
    slug: str
    folder: str
    title: str
    treatment: str
    video: str
    caption: str  # SHA-256 of UTF-8 text with canonical LF
    qa: str


CATALOG = {
    r.slug: r
    for r in (
        Release(
            "mars-blue-hour",
            "space-shorts/mars-blue-hour",
            "Orange or blue?",
            "Colour prediction and reveal",
            "bd9ccf268c02c84d41dea95cf991165a8b70cb1f74ad844c4bae2f44d03bd548",
            "a40d6c69390eba32ec4de8377e5e7c138ef59d99d5d5a2758c605531a4033d13",
            "f4fdf48e2132db2c334e8b06335693ddf78e04efec6c0037e75f863a0d73c82a",
        ),
        Release(
            "moon-chair-test",
            "space-shorts/moon-chair-test",
            "Does the Moon spin?",
            "Follow-the-dot demonstration",
            "5ec26d73d8763059388835432a566a3476eb05cabfb9796f9fd4024d6fbcb998",
            "fd3f563874e7f07d0e456370aedecae6583b8045bf04c9ae6fd98bd9127652bf",
            "61db30aa8ab95800d3a7e60ecd76480653edc4b0e3281302876967a14e50d0b7",
        ),
        Release(
            "venus-clock-race",
            "space-shorts/venus-clock-race",
            "A year or a spin?",
            "Race between two clocks",
            "a7709a07eeacd60d9b7b5ea6bb667185000fe1bd4748cf7fa67683c177ad7474",
            "057a92efa1e8e7ab79520b595683ae4987ba2862e8286daf892a4319b8649697",
            "5fbdf1732ec425e1de5b917a96cea08a9175e5b1ee1f4603a0244ccd5ff2f473",
        ),
        Release(
            "falling-together",
            "falling-together",
            "Why doesn’t this pencil drop?",
            "Change of reference frame",
            "c1595a5d705e123364218bf25113788eec5d2ce11386d292076a068236ea7a7e",
            "37eeca9ec2c4178c7a652a0c606c20094009a3a9f5b995d20c8d181e85b63e21",
            "b62fb49a66f5c3f77deb535b506a47c03906f5ad64708cb58332200b5e0a6021",
        ),
    )
}
