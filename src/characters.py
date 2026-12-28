"""How each figure must look, and each deity's verse.

Looks follow the epics and Puranas as commonly depicted. Only add a verse here after checking it
word for word; the story model is never allowed to write one.
"""

HEROIC = "strong, calm, bold and confident"

LOOKS = {
    "hanuman_child": ("child Hanuman, a chubby vanara toddler with a soft pink monkey muzzle, golden-brown fur, "
                      "big brown eyes, white U-shaped tilak with a red dot, jewelled gold headband, gold earrings "
                      "and necklaces, red silk dhoti, long curled monkey tail"),
    "hanuman": (f"adult Hanuman, a mighty muscular vanara hero, {HEROIC}, monkey face with reddish muzzle, "
                "golden-tawny fur, golden crown, gold earrings and armlets, sacred thread, red silk dhoti, long "
                "raised monkey tail, holding upright by its thick handle a large golden gada resting on his shoulder: a mace with one huge round ornate head and no blade"),
    "rama": (f"Lord Rama, a tall young prince, {HEROIC}, dusky blue-tinted skin, broad shoulders, long arms, large reddish-tinged lotus eyes, "
             "golden crown, yellow silk dhoti, gold ornaments, a great wooden bow and a quiver of arrows"),
    "rama_exile": (f"Lord Rama in forest exile, {HEROIC}, dusky blue-tinted skin, long arms, lotus eyes, matted "
                   "hair tied high, simple saffron bark-cloth, rudraksha beads, a great bow and quiver"),
    "sita": ("Devi Sita, graceful and inwardly strong, radiant golden complexion, long black braided hair, "
             "modest red and yellow sari, gentle gold jewellery"),
    "lakshmana": (f"Lakshmana, young warrior, {HEROIC}, golden-fair skin, matted hair tied high, saffron "
                  "bark-cloth, bow and quiver, watchful eyes"),
    "bharata": ("Prince Bharata living as an ascetic, dusky skin like Rama, matted hair, plain bark-cloth, "
                "beads, lean and resolute, noble face"),
    "shabari": ("Shabari, a very old forest ascetic woman with white hair, deeply lined kind face, simple ochre "
                "cloth fully covering her, rudraksha beads"),
    "ravana": (f"Ravana, a towering powerful king of Lanka, {HEROIC}, ten crowned heads in a row, dark "
               "complexion, heavy gold armour and ornaments"),
    "krishna_child": ("child Krishna, a chubby blue-skinned toddler, curly black hair with a peacock feather, "
                      "yellow silk dhoti, pearl necklaces, gold anklets, playful eyes"),
    "krishna": (f"Lord Krishna, {HEROIC}, serene smile, deep blue skin, peacock feather in a golden crown, "
                "golden-yellow silk dhoti, yellow karnikara blossoms at his ears, long vaijayanti flower garland, a "
                "bamboo flute"),
    "arjuna": (f"Arjuna, athletic Pandava archer, {HEROIC}, dusky skin, golden crown and armour, the great "
               "Gandiva bow"),
    "bhima": f"Bhima, a huge immensely muscular Pandava, {HEROIC}, moustache, golden ornaments, a heavy gada",
    "yudhishthira": "Yudhishthira, dignified calm Pandava king, golden crown, white and gold royal garments",
    "draupadi": ("Queen Draupadi, fierce and dignified, dark glowing complexion, very long black hair, large "
                 "lotus eyes, full modest royal sari and gold jewellery"),
    "bhishma": (f"Bhishma, an aged but mighty warrior, {HEROIC}, long white hair and white beard, white garments, "
                "silver armour, great bow"),
    "karna": f"Karna, noble warrior, {HEROIC}, radiant golden armour fused to his chest and golden earrings, bow",
    "abhimanyu": "Abhimanyu, a brave youth of sixteen, golden armour, bright determined eyes",
    "ekalavya": "Ekalavya, a lean young forest archer, dark skin, tied black hair, plain cloth, wooden bow",
    "shiva": ("Lord Shiva, powerful and serene, camphor-white skin, blue throat, matted hair with crescent moon "
              "and flowing Ganga, third eye closed on his forehead, serpent around his neck, rudraksha beads, "
              "tiger-skin garment, trishula trident"),
    "parvati": "Devi Parvati, serene and powerful, golden complexion, red silk sari, golden crown",
    "ganesha": ("Lord Ganesha, elephant head with one tusk whole and one broken, large fan-shaped ears, big round "
                "belly, reddish complexion, red silk garments, golden crown, four arms: a noose, an elephant goad, "
                "his broken tusk, and one hand blessing; a small mouse at his feet"),
    "vishnu": ("Lord Vishnu, skin dark blue like a rain cloud, four arms holding conch, discus, mace and lotus, "
               "Srivatsa mark and Kaustubha jewel on his chest, tall golden crown, yellow silk, majestic and calm"),
    "lakshmi": ("Devi Lakshmi, radiant golden complexion, red silk sari, golden crown, seated on a pink lotus, "
                "holding lotus flowers"),
    "saraswati": ("Devi Saraswati, fair and serene, pure white silk sari, playing a veena, seated on a white lotus, "
                  "a white swan beside her"),
    "durga": ("Devi Durga, fearless warrior goddess, golden complexion, red sari, golden crown, eight arms holding "
              "trident, discus, conch, sword, bow, mace, lotus and one hand blessing, seated on a lion"),
    "vikramaditya": (f"King Vikramaditya, a tall powerful Indian king of about thirty, {HEROIC}, short black beard, "
                     "golden crown, deep red royal angarkha with gold belt, sword at his side"),
    "betaal": ("Betaal, a lean eerie spirit with pale blue-green skin, long wild grey-black hair, pointed ears, "
               "glowing amber eyes, sly grin, tattered grey cloth fully covering him"),
    "prahlada": "Prahlada, a small devout boy with folded hands, simple yellow dhoti, fearless peaceful face",
    "dhruva": "Dhruva, a small determined boy ascetic, simple bark cloth, tied hair, steady bright eyes",
    "markandeya": "Markandeya, a devout boy sage, white dhoti, tied hair, rudraksha beads",
    "sudama": "Sudama, a thin humble poor brahmin with a kind face, worn white dhoti, sacred thread",
}

# (mood for the music, verse shown and spoken at the end)
DEITIES = {
    "hanuman": ("heroic", "मनोजवं मारुततुल्यवेगं जितेन्द्रियं बुद्धिमतां वरिष्ठम्।\n"
                          "वातात्मजं वानरयूथमुख्यं श्रीरामदूतं शरणं प्रपद्ये॥"),
    "rama": ("devotional", "रामाय रामभद्राय रामचन्द्राय वेधसे।\nरघुनाथाय नाथाय सीतायाः पतये नमः॥"),
    "krishna": ("sweet", "वसुदेवसुतं देवं कंसचाणूरमर्दनम्।\nदेवकीपरमानन्दं कृष्णं वन्दे जगद्गुरुम्॥"),
    "gita": ("sweet", "कर्मण्येवाधिकारस्ते मा फलेषु कदाचन।\nमा कर्मफलहेतुर्भूर्मा ते सङ्गोऽस्त्वकर्मणि॥"),
    "shiva": ("solemn", "कर्पूरगौरं करुणावतारं संसारसारं भुजगेन्द्रहारम्।\n"
                        "सदावसन्तं हृदयारविन्दे भवं भवानीसहितं नमामि॥"),
    "ganesha": ("sweet", "वक्रतुण्ड महाकाय सूर्यकोटिसमप्रभ।\nनिर्विघ्नं कुरु मे देव सर्वकार्येषु सर्वदा॥"),
    "vishnu": ("devotional", "शान्ताकारं भुजगशयनं पद्मनाभं सुरेशं विश्वाधारं गगनसदृशं मेघवर्णं शुभाङ्गम्।\n"
                             "लक्ष्मीकान्तं कमलनयनं योगिभिर्ध्यानगम्यं वन्दे विष्णुं भवभयहरं सर्वलोकैकनाथम्॥"),
    "devi": ("devotional", "सर्वमङ्गलमाङ्गल्ये शिवे सर्वार्थसाधिके।\n"
                           "शरण्ये त्र्यम्बके गौरि नारायणि नमोऽस्तु ते॥"),
}
