# Known limits

The engine reads the written text with fixed rules. What the writing does not show is not guessed.

1. **Unvocalised text.** Vowels are not added. Only a few function words with a certain reading are recognised.
2. **Wrong or misplaced ḥarakāt** give a result that follows the mistake.
3. **Particles و، ف، ب، ل، س.** The first letter of a word can be a particle or part of the root. The engine uses the ḥarakāt and closed
   word lists in `arabic_transliterator/data/`. A word that is not listed may be split wrongly, most often one beginning with ف. The word فَلَك
   “falak” cannot be told apart from فَلَكَ “fa laka”. For the same reason the prefix سَ (سَيَكُوْنُ) is never separated, although some
   academic systems write it with a hyphen (`sa-yakūn`).
4. **Proper names.** Capitals are given only to names in a short list, and only in `baalwi-en` and `baalwi-id`. In the other systems, adjust
   names yourself.
5. **I‘rāb and pause.** Final vowels are written within a sentence, and the last word is read in pause. For book titles or prose in ALA-LC,
   IJMES, and DMG, the pausal form of each word has to be adjusted by hand.
6. **Tanwīn in ALA-LC.** The few words that should keep it, such as قَاضٍ (`qāḍin`), are written without it.
7. **Initial hamzah in DMG.** An alif without a hamzah sign followed by an unvowelled letter is taken as hamzat al-waṣl. Write أ or إ if the
   hamzah should appear.
8. **Arabic digits at the end of a line** are taken as a verse number and replaced by a full stop. Use Latin digits to keep the number.
9. **Special readings in the Ḥafṣ transmission** (imālah, tashīl, saktah, س above ص) are recognised only when their signs are written.
   Ishmām is not marked.

Transliteration does not replace learning Arabic, especially learning to recite the Qur'an with a teacher.
