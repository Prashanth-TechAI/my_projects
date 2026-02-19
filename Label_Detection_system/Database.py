from typing import Dict, Any

# Seed oil database:
def seed_oil_database() -> Dict[str, Dict[str, Any]]:

    seed_oil_list = {
        # S.N 1: Soybean Oil
        'soybean oil': {
            'canonical': 'Soybean Oil',
            'aliases': [
                'glycine max oil', 'hydrogenated soybean oil', 'partially hydrogenated soybean oil',
                'organic soybean oil', 'non-gmo soybean oil', 'cold-pressed soybean oil',
                'refined soybean oil', 'soy oil', 'defatted soybean oil', 'soybean-oil',
                'soybeanoil', 'high linoleic soybean oil', 'low trans soybean oil', 'soya oil', 'soja oil','soybean oil'
            ]
        },
        # S.N 2: Sunflower Oil
        'sunflower oil': {
            'canonical': 'Sunflower Oil',
            'aliases': [
                'helianthus annuus seed oil', 'high oleic sunflower oil', 'refined sunflower oil',
                'cold-pressed sunflower oil', 'organic sunflower oil', 'expeller-pressed sunflower oil',
                'unrefined sunflower oil', 'sunflower seed oil', 'sunflower oil (non-gmo)',
                'hydrogenated sunflower oil', 'partially hydrogenated sunflower oil', 'sunflower-oil',
                'high oleic', 'standard oleic sunflower oil', 'mid oleic sunflower oil'
            ]
        },
        # S.N 3: Canola Oil
        'canola oil': {
            'canonical': 'Canola Oil',
            'aliases': [
                'rapeseed oil (low erucic acid)', 'brassica napus oil', 'brassica rapa oil',
                'expeller-pressed canola oil', 'organic canola oil', 'cold-pressed canola oil',
                'refined canola oil', 'high oleic canola oil', 'hydrogenated canola oil',
                'partially hydrogenated canola oil', 'canola-oil', 'canolaoil',
                'low erucic acid rapeseed oil', 'lear oil', 'Rapeseed Oil'
            ]
        },
        # S.N 4: Safflower Oil
        'safflower oil': {
            'canonical': 'Safflower Oil',
            'aliases': [
                'carthamus tinctorius seed oil', 'high oleic safflower oil', 'refined safflower oil',
                'cold-pressed safflower oil', 'organic safflower oil', 'expeller-pressed safflower oil',
                'hydrogenated safflower oil', 'high linoleic safflower oil'
            ]
        },
        # S.N 5: Cottonseed Oil
        'cottonseed oil': {
            'canonical': 'Cottonseed Oil',
            'aliases': [
                'gossypium hirsutum seed oil', 'refined cottonseed oil', 'hydrogenated cottonseed oil',
                'partially hydrogenated cottonseed oil', 'cold-pressed cottonseed oil',
                'organic cottonseed oil', 'cotton seed oil', 'cottonseed-oil'
            ]
        },
        # S.N 6: Sesame Oil
        'sesame oil': {
            'canonical': 'Sesame Oil',
            'aliases': [
                'sesamum indicum seed oil', 'toasted sesame oil', 'cold-pressed sesame oil',
                'refined sesame oil', 'organic sesame oil', 'unrefined sesame oil',
                'roasted sesame oil', 'sesame-oil', 'til oil', 'gingelly oil',
                'benne oil'
            ]
            
        },
        # S.N 7: Flaxseed Oil
        'flaxseed oil': {
            'canonical': 'Flaxseed Oil',
            'aliases': [
                'linum usitatissimum seed oil', 'cold-pressed flaxseed oil', 'organic flaxseed oil',
                'unrefined flax seed oil', 'flax oil', 'linseed oil', 'flaxseed-oil'
            ]
        },
        # S.N 8: Chia Seed Oil
        'chia seed oil': {
            'canonical': 'Chia Seed Oil',
            'aliases': ['salvia hispanica seed oil', 'cold-pressed chia oil', 'organic chia seed oil', 'chia-oil']
        },
        # S.N 9: Hemp Seed Oil
        'hemp seed oil': {
            'canonical': 'Hemp Seed Oil',
            'aliases': [
                'cannabis sativa seed oil', 'cold-pressed hemp oil', 'unrefined hemp seed oil',
                'organic hemp oil', 'hempseed oil', 'hemp-oil', 'industrial hemp oil'
            ]
        },
        # S.N 10: Pumpkin Seed Oil
        'pumpkin seed oil': {
            'canonical': 'Pumpkin Seed Oil',
            'aliases': [
                'cucurbita pepo seed oil', 'cold-pressed pumpkin oil', 'roasted pumpkin seed oil',
                'organic pumpkin seed oil', 'pumpkinseed oil', 'styrian pumpkin seed oil'
            ]
        },
        # S.N 11: Grape Seed Oil
        'grape seed oil': {
            'canonical': 'Grape Seed Oil',
            'aliases': [
                'vitis vinifera seed oil', 'cold-pressed grape seed oil', 'refined grapeseed oil',
                'organic grape seed oil', 'grape-seed oil', 'grapeseed oil'
            ]
            
        },
        # S.N 12: Corn Oil
        'corn oil': {
            'canonical': 'Corn Oil',
            'aliases': [
                'zea mays oil', 'refined corn oil', 'cold-pressed corn oil', 'organic corn oil',
                'hydrogenated corn oil', 'partially hydrogenated corn oil', 'maize oil',
                'expeller-pressed corn oil'
            ]
        },
        # S.N 13: Peanut Oil
        'peanut oil': {
            'canonical': 'Peanut Oil',
            'aliases': [
                'arachis hypogaea oil', 'refined peanut oil', 'cold-pressed peanut oil',
                'organic peanut oil', 'hydrogenated peanut oil', 'roasted peanut oil', 'peanut-oil',
                'groundnut oil', 'monkey nut oil'
            ]
        },
        # S.N 14: Rice Bran Oil
        'rice bran oil': {
            'canonical': 'Rice Bran Oil',
            'aliases': [
                'oryza sativa bran oil', 'refined rice bran oil', 'cold-pressed rice bran oil',
                'organic rice bran oil', 'stabilized rice bran oil'
            ],
            
        },
        # S.N 15: Camelina Oil
        'camelina oil': {
            'canonical': 'Camelina Oil',
            'aliases': ['camelina sativa seed oil', 'cold-pressed camelina oil', 'organic camelina oil', 'wild flax oil'],
            
        },
        # S.N 16: Perilla Oil
        'perilla oil': {
            'canonical': 'Perilla Oil',
            'aliases': ['perilla frutescens seed oil', 'cold-pressed perilla seed oil', 'organic perilla oil', 'shiso oil'],
            
        },
        # S.N 17: Poppyseed Oil
        'poppyseed oil': {
            'canonical': 'Poppyseed Oil',
            'aliases': ['papaver somniferum seed oil', 'cold-pressed poppy seed oil', 'refined poppyseed oil', 'poppy seed oil'],
            'category': 'seed_oil', 'omega6_content': 'high'
        },
        # S.N 18: Walnut Oil
        'walnut oil': {
            'canonical': 'Walnut Oil',
            'aliases': ['juglans regia seed oil', 'cold-pressed walnut oil', 'refined walnut oil', 'english walnut oil']
           
        },
        # S.N 19: Hazelnut Oil
        'hazelnut oil': {
            'canonical': 'Hazelnut Oil',
            'aliases': ['corylus avellana oil', 'cold-pressed hazelnut oil', 'filbert oil']
            
        },
        # S.N 20: Pine Nut Oil
        'pine nut oil': {
            'canonical': 'Pine Nut Oil',
            'aliases': ['pinus spp. seed oil', 'cold-pressed pine nut oil', 'siberian pine nut oil', 'cedar nut oil']
           
        },
        # S.N 21: Black Seed Oil
        'black seed oil': {
            'canonical': 'Black Seed Oil',
            'aliases': ['nigella sativa seed oil', 'black cumin seed oil', 'kalonji oil']
            
        },
        # S.N 22: Apricot Kernel Oil
        'apricot kernel oil': {
            'canonical': 'Apricot Kernel Oil',
            'aliases': ['prunus armeniaca kernel oil', 'cold-pressed apricot oil', 'apricot pit oil']
            
        },
        # S.N 23: Peach Kernel Oil
        'peach kernel oil': {
            'canonical': 'Peach Kernel Oil',
            'aliases': ['prunus persica kernel oil', 'cold-pressed peach kernel oil', 'peach pit oil']
        },
        # S.N 24: Cherry Kernel Oil
        'cherry kernel oil': {
            'canonical': 'Cherry Kernel Oil',
            'aliases': ['prunus avium kernel oil', 'sweet cherry kernel oil', 'cherry pit oil']
        },
        # S.N 25: Mustard Seed Oil
        'mustard seed oil': {
            'canonical': 'Mustard Seed Oil',
            'aliases': [
                'brassica juncea oil', 'brassica nigra oil', 'cold-pressed mustard oil',
                'sarson ka tel', 'kachi ghani mustard oil', 'black mustard oil',
                'yellow mustard oil', 'rai oil', 'brown mustard oil', 'oriental mustard oil'
            ]
           
        },
        # S.N 26: Niger Seed Oil
        'niger seed oil': {
            'canonical': 'Niger Seed Oil',
            'aliases': ['guizotia abyssinica oil', 'ramtil oil', 'niger oil', 'blackseed oil (regional)', 'nyjer oil']
            
        },
        # S.N 27: Linseed Oil
        'linseed oil': {
            'canonical': 'Linseed Oil',
            'aliases': [
                'linum usitatissimum oil', 'food-grade linseed oil', 'cold-pressed linseed oil'
            ]
            
        },
        # S.N 28: Castor Oil
        'castor oil': {
            'canonical': 'Castor Oil',
            'aliases': [
                'ricinus communis seed oil', 'food-grade castor oil', 'cold-pressed castor oil',
                'jamaican black castor oil'
            ]
            
        },
        # S.N 29: Pomegranate Seed Oil
        'pomegranate seed oil': {
            'canonical': 'Pomegranate Seed Oil',
            'aliases': ['punica granatum seed oil', 'cold-pressed pomegranate oil', 'organic pomegranate seed oil']
            
        },
        # S.N 30: Borage Seed Oil
        'borage seed oil': {
            'canonical': 'Borage Seed Oil',
            'aliases': ['borago officinalis seed oil', 'cold-pressed borage oil', 'starflower oil']
            
        },
        # S.N 31: Meadowfoam Seed Oil
        'meadowfoam seed oil': {
            'canonical': 'Meadowfoam Seed Oil',
            'aliases': ['limnanthes alba seed oil', 'meadowfoam oil']
            
        },
        # S.N 32: Sacha Inchi Oil
        'sacha inchi oil': {
            'canonical': 'Sacha Inchi Oil',
            'aliases': ['plukenetia volubilis seed oil', 'inca peanut oil', 'cold-pressed sacha inchi seed oil', 'mountain peanut oil']
            
        },
        # S.N 33: Papaya Seed Oil
        'papaya seed oil': {
            'canonical': 'Papaya Seed Oil',
            'aliases': ['carica papaya seed oil', 'cold-pressed papaya oil', 'pawpaw seed oil']
            
        },
        # S.N 34: Ben Oil (Moringa)
        'ben oil': {
            'canonical': 'Ben Oil (Moringa)',
            'aliases': ['moringa oleifera seed oil', 'behen oil', 'moringa seed oil', 'cold-pressed ben oil', 'drumstick seed oil']
            
        },
        # S.N 35: Taramira Oil
        'taramira oil': {
            'canonical': 'Taramira Oil',
            'aliases': ['eruca sativa seed oil', 'jamba oil', 'arugula seed oil', 'rocket seed oil']
            
        },
        # S.N 36: Amaranth Oil
        'amaranth oil': {
            'canonical': 'Amaranth Oil',
            'aliases': ['amaranthus spp. seed oil', 'cold-pressed amaranth oil', 'amaranth seed oil']
           
        },
        # S.N 37: Pracaxi Seed Oil
        'pracaxi seed oil': {
            'canonical': 'Pracaxi Seed Oil',
            'aliases': ['pentaclethra macroloba seed oil', 'pracaxi oil', 'amazonian seed oil']
            
        },
        # S.N 38: Sea Buckthorn Seed Oil
        'sea buckthorn seed oil': {
            'canonical': 'Sea Buckthorn Seed Oil',
            'aliases': ['hippophae rhamnoides seed oil', 'cold-pressed sea buckthorn oil', 'seaberry seed oil']
           
        },
        # S.N 39: Rubber Seed Oil
        'rubber seed oil': {
            'canonical': 'Rubber Seed Oil',
            'aliases': ['hevea brasiliensis seed oil', 'rubber tree seed oil']
            
        },
        # S.N 40: Pequi Oil
        'pequi oil': {
            'canonical': 'Pequi Oil',
            'aliases': ['caryocar brasiliense seed oil', 'brazilian pequi seed oil']
            
        },
        # S.N 41: Okra Seed Oil
        'okra seed oil': {
            'canonical': 'Okra Seed Oil',
            'aliases': ['abelmoschus esculentus seed oil', 'lady finger seed oil']
            
        },
        # S.N 42: Sacha Oil
        'sacha oil': {
            'canonical': 'Sacha Oil',
            'aliases': ['plukenetia spp.']
            
        },
        # S.N 43: Evening Primrose Oil
        'evening primrose oil': {
            'canonical': 'Evening Primrose Oil',
            'aliases': ['oenothera biennis seed oil', 'cold-pressed evening primrose oil', 'epo oil']
        },
        # S.N 44: Thistle Oil
        'thistle oil': {
            'canonical': 'Thistle Oil',
            'aliases': ['silybum marianum seed oil', 'milk thistle seed oil', 'blessed thistle oil']
        },
        # S.N 45: Rosehip Seed Oil
        'rosehip seed oil': {
            'canonical': 'Rosehip Seed Oil',
            'aliases': ['rosa canina seed oil', 'rosa mosqueta seed oil', 'cold-pressed rosehip oil']
        },
        # S.N 46: Blackcurrant Seed Oil
        'blackcurrant seed oil': {
            'canonical': 'Blackcurrant Seed Oil',
            'aliases': ['ribes nigrum seed oil', 'black currant seed oil', 'cassis seed oil']
        },
        # S.N 47: Watermelon Seed Oil
        'watermelon seed oil': {
            'canonical': 'Watermelon Seed Oil',
            'aliases': ['citrullus lanatus seed oil', 'kalahari melon seed oil', 'cold-pressed watermelon seed oil']
        },
        # S.N 48: Baobab Seed Oil
        'baobab seed oil': {
            'canonical': 'Baobab Seed Oil',
            'aliases': ['adansonia digitata seed oil', 'african baobab seed oil']
        },
        # S.N 49: Marula Seed Oil
        'marula seed oil': {
            'canonical': 'Marula Seed Oil',
            'aliases': ['sclerocarya birrea seed oil', 'african marula oil']
        },
        # S.N 50: Passion Fruit Seed Oil
        'passion fruit seed oil': {
            'canonical': 'Passion Fruit Seed Oil',
            'aliases': ['passiflora edulis seed oil', 'maracuja seed oil']
        },
        # S.N 51: Kiwi Seed Oil
        'kiwi seed oil': {
            'canonical': 'Kiwi Seed Oil',
            'aliases': ['actinidia chinensis seed oil', 'chinese gooseberry seed oil']
        },
        # S.N 52: Tomato Seed Oil
        'tomato seed oil': {
            'canonical': 'Tomato Seed Oil',
            'aliases': ['solanum lycopersicum seed oil', 'lycopene seed oil']
        },
        # S.N 53: Cucumber Seed Oil
        'cucumber seed oil': {
            'canonical': 'Cucumber Seed Oil',
            'aliases': ['cucumis sativus seed oil']
        },
        # S.N 54: Radish Seed Oil
        'radish seed oil': {
            'canonical': 'Radish Seed Oil',
            'aliases': ['raphanus sativus seed oil']
        },
        # S.N 55: Turnip Seed Oil
        'turnip seed oil': {
            'canonical': 'Turnip Seed Oil',
            'aliases': ['brassica rapa seed oil']
        },
        # S.N 56: Cabbage Seed Oil
        'cabbage seed oil': {
            'canonical': 'Cabbage Seed Oil',
            'aliases': ['brassica oleracea seed oil']
        },
        # S.N 57: Carrot Seed Oil
        'carrot seed oil': {
            'canonical': 'Carrot Seed Oil',
            'aliases': ['daucus carota seed oil', 'wild carrot seed oil']
        },
        # S.N 58: Lettuce Seed Oil
        'lettuce seed oil': {
            'canonical': 'Lettuce Seed Oil',
            'aliases': ['lactuca sativa seed oil']
        },
        # S.N 59: Onion Seed Oil
        'onion seed oil': {
            'canonical': 'Onion Seed Oil',
            'aliases': ['allium cepa seed oil']
        },
        # S.N 60: Caraway Seed Oil
        'caraway seed oil': {
            'canonical': 'Caraway Seed Oil',
            'aliases': ['carum carvi seed oil']
        },
        # S.N 61: Fennel Seed Oil
        'fennel seed oil': {
            'canonical': 'Fennel Seed Oil',
            'aliases': ['foeniculum vulgare seed oil']
        },
        # S.N 62: Coriander Seed Oil
        'coriander seed oil': {
            'canonical': 'Coriander Seed Oil',
            'aliases': ['coriandrum sativum seed oil', 'cilantro seed oil', 'dhania seed oil']
        },
        # S.N 63: Cumin Seed Oil
        'cumin seed oil': {
            'canonical': 'Cumin Seed Oil',
            'aliases': ['cuminum cyminum seed oil', 'jeera seed oil']
        },
        # S.N 64: Dill Seed Oil
        'dill seed oil': {
            'canonical': 'Dill Seed Oil',
            'aliases': ['anethum graveolens seed oil']
        },
        # S.N 65: Anise Seed Oil
        'anise seed oil': {
            'canonical': 'Anise Seed Oil',
            'aliases': ['pimpinella anisum seed oil']
        },
        # S.N 66: Star Anise Seed Oil
        'star anise seed oil': {
            'canonical': 'Star Anise Seed Oil',
            'aliases': ['illicium verum seed oil']
        },
        # S.N 67: Cardamom Seed Oil
        'cardamom seed oil': {
            'canonical': 'Cardamom Seed Oil',
            'aliases': ['elettaria cardamomum seed oil', 'elaichi seed oil']
        },
        # S.N 68: Fenugreek Seed Oil
        'fenugreek seed oil': {
            'canonical': 'Fenugreek Seed Oil',
            'aliases': ['trigonella foenum-graecum seed oil', 'methi seed oil']
        },
        # S.N 69: Celery Seed Oil
        'celery seed oil': {
            'canonical': 'Celery Seed Oil',
            'aliases': ['apium graveolens seed oil']
        },
        # S.N 70: Parsley Seed Oil
        'parsley seed oil': {
            'canonical': 'Parsley Seed Oil',
            'aliases': ['petroselinum crispum seed oil']
        },
        # S.N 71: Quinoa Seed Oil
        'quinoa seed oil': {
            'canonical': 'Quinoa Seed Oil',
            'aliases': ['chenopodium quinoa seed oil']
        },
        # S.N 72: Buckwheat Seed Oil
        'buckwheat seed oil': {
            'canonical': 'Buckwheat Seed Oil',
            'aliases': ['fagopyrum esculentum seed oil']
        },
        # S.N 73: Millet Seed Oil
        'millet seed oil': {
            'canonical': 'Millet Seed Oil',
            'aliases': ['panicum miliaceum seed oil', 'pearl millet seed oil']
        },
        # S.N 74: Sorghum Seed Oil
        'sorghum seed oil': {
            'canonical': 'Sorghum Seed Oil',
            'aliases': ['sorghum bicolor seed oil']
        },
        # S.N 75: Teff Seed Oil
        'teff seed oil': {
            'canonical': 'Teff Seed Oil',
            'aliases': ['eragrostis tef seed oil']
        },
        # S.N 76: Oat Seed Oil
        'oat seed oil': {
            'canonical': 'Oat Seed Oil',
            'aliases': ['avena sativa seed oil']
        },
        # S.N 77: Barley Seed Oil
        'barley seed oil': {
            'canonical': 'Barley Seed Oil',
            'aliases': ['hordeum vulgare seed oil','Barley Seed Oil']
        },
        # S.N 78: Wheat Germ Oil
        'wheat germ oil': {
            'canonical': 'Wheat Germ Oil',
            'aliases': ['triticum aestivum germ oil', 'wheat embryo oil', 'Wheat Germ Oil']
        },
        # S.N 79: Rye Seed Oil
        'rye seed oil': {
            'canonical': 'Rye Seed Oil',
            'aliases': ['secale cereale seed oil']
        },
        # S.N 80: Spelt Seed Oil
        'spelt seed oil': {
            'canonical': 'Spelt Seed Oil',
            'aliases': ['triticum spelta seed oil', 'spelt seed oil']
        },
        'palm oil': {
            'canonical': 'Palm Oil',
            'aliases': [
                'elaeis guineensis oil', 'refined palm oil', 'hydrogenated palm oil',
                'partially hydrogenated palm oil', 'organic palm oil', 'cold-pressed palm oil',
                'palmolein', 'palm kernel oil', 'palm stearin', 'palm fruit oil',
                'red palm oil', 'fractionated palm oil', 'palm shortening',
                'palm-oil', 'palmoil'
            ]
        }
    }
    return seed_oil_list


# Regulatory terms for seed oils :
def regulatory_terms() -> Dict[str, Dict[str, Any]]:
    return {
        "edible vegetable oil": {
            "category": "seed_oil_generic",
            "canonical": None,
            "suppress_output": True,
            "aliases": [
                "vegetable oil", "veg oil", "plant oil", "edible veg oil",
                "edible oil", "refined edible oil", "refined edible vegetable oil",
                "refined veg oil", "vegetable edible oil", "salad oil", "cooking oil"
            ]
        },
        "refined vegetable oil": {
            "category": "seed_oil_generic",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["refined veg oil", "refined edible veg oil", "processed vegetable oil"]
        },
        "blended edible vegetable oil": {
            "category": "seed_oil_blend",
            "canonical": None,
            "suppress_output": True,
            "aliases": [
                "edible oil blend", "vegetable oil blend", "veg oil blend",
                "blended veg oil", "blended edible oil", "mixed vegetable oil",
                "multi-seed oil", "oil blend", "80/20 blend", "50/50 blend"
            ]
        },
        "vegetable fat": {
            "category": "seed_oil_generic",
            "canonical": None,
            "suppress_output": True,
            "aliases": [
                "edible vegetable fat", "veg fat", "edible veg fat",
                "refined vegetable fat", "plant fat", "vegetable solid fat",
                "refined veg fat"
            ]
        },
        "refined vegetable fat": {
            "category": "seed_oil_generic",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["refined veg fat", "refined edible veg fat", "processed vegetable fat"]
        },

        "hydrogenated vegetable oil": {
            "category": "seed_oil_processed",
            "canonical": None,
            "suppress_output": True,
            "aliases": [
                "hydrogenated veg oil", "hydrogenated edible oil",
                "hardened vegetable oil"
            ]
        },
        "partially hydrogenated vegetable oil": {
            "category": "seed_oil_processed",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["partially hydrogenated veg oil", "phvo", "trans fat oil"]
        },
        "hydrogenated vegetable fat": {
            "category": "seed_oil_processed",
            "canonical": None,
            "suppress_output": True,
            "aliases": [
                "vanaspati", "vegetable shortening", "bakery shortening",
                "hardened vegetable fat", "dalda", "banaspati"
            ]
        },
        "partially hydrogenated vegetable fat": {
            "category": "seed_oil_processed",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["partially hydrogenated veg fat", "phvf"]
        },

        "vegetable shortening": {
            "category": "seed_oil_shortening",
            "canonical": None,
            "suppress_output": True,
            "aliases": [
                "shortening", "veg shortening", "bakery shortening",
                "shortening (vegetable)", "all-purpose shortening", "solid shortening"
            ]
        },
        "margarine": {
            "category": "seed_oil_margarine",
            "canonical": None,
            "suppress_output": True,
            "aliases": [
                "soft margarine", "hard margarine", "table margarine",
                "bakery margarine", "vegetable margarine", "plant margarine",
                "butter substitute"
            ]
        },

        "frying oil": {
            "category": "seed_oil_generic",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["deep frying oil", "fry oil blend", "vegetable frying oil", "deep fry oil"]
        },
        "cooking oil": {
            "category": "seed_oil_generic",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["vegetable cooking oil", "refined cooking oil", "culinary oil"]
        },
        "refined edible oil": {
            "category": "seed_oil_generic",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["refined oil", "processed edible oil"]
        },
        "blended oil": {
            "category": "seed_oil_blend",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["blended cooking oil", "blended frying oil", "oil mixture", "premium blend oil"]
        },

        # European / multilingual generics (suppressed)
        "edible fat": {
            "category": "seed_oil_generic",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["food fat", "culinary fat", "cooking fat"]
        },
        "aceite vegetal": {
            "category": "seed_oil_generic",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["aceite de cocina", "aceite comestible", "aceite refinado"]
        },
        "huile végétale": {
            "category": "seed_oil_generic",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["huile de cuisine", "huile comestible", "huile raffinée"]
        },
        "olio vegetale": {
            "category": "seed_oil_generic",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["olio da cucina", "olio commestibile"]
        },
        "öl": {
            "category": "seed_oil_generic",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["pflanzenöl", "speiseöl", "kochöl"]
        },

        # Processing / quality / method — keep for context, suppress output
        "interesterified fat": {
            "category": "seed_oil_processed",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["interesterified vegetable oil", "enzymatically modified oil", "structured lipid"]
        },
        "fractionated oil": {
            "category": "seed_oil_processed",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["fractionated vegetable oil", "hard fraction oil", "liquid fraction oil"]
        },
        "winterized oil": {
            "category": "seed_oil_processed",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["dewaxed oil", "clarified oil"]
        },
        "deodorized oil": {
            "category": "seed_oil_processed",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["deodourized oil", "neutralized oil"]
        },
        "rbd oil": {
            "category": "seed_oil_processed",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["refined bleached deodorized oil"]
        },

        # Regional / extraction flags — suppressed
        "ghani oil": {
            "category": "seed_oil_traditional",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["kachi ghani oil", "cold pressed oil", "wood pressed oil", "traditional pressed oil"]
        },
        "expeller pressed oil": {
            "category": "seed_oil_mechanical",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["mechanically extracted oil", "pressed oil", "expeller oil"]
        },
        "solvent extracted oil": {
            "category": "seed_oil_chemical",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["hexane extracted oil", "chemically extracted oil"]
        },

        # Certifications / misc — suppressed
        "organic oil": {
            "category": "seed_oil_certified",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["certified organic oil", "bio oil", "natural oil"]
        },
        "non-gmo oil": {
            "category": "seed_oil_certified",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["gmo-free oil", "genetically unmodified oil"]
        },
        "kosher oil": {
            "category": "seed_oil_certified",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["kosher certified oil", "kosher approved oil"]
        },
        "halal oil": {
            "category": "seed_oil_certified",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["halal certified oil", "halal approved oil"]
        },
        "bulk oil": {
            "category": "seed_oil_generic",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["tank oil", "storage oil"]
        },
        "bottled oil": {
            "category": "seed_oil_generic",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["packaged oil", "retail oil"]
        },
        "confectionery oil": {
            "category": "seed_oil_application",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["candy making oil", "chocolate oil substitute"]
        },
        "pharmaceutical oil": {
            "category": "seed_oil_application",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["medicinal oil", "drug grade oil"]
        },
        "cosmetic oil": {
            "category": "seed_oil_application",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["beauty oil", "skincare oil", "personal care oil"]
        },
        "tropical oil": {
            "category": "seed_oil_climate",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["hot climate oil", "heat resistant oil"]
        },
        "temperate oil": {
            "category": "seed_oil_climate",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["moderate climate oil", "standard climate oil"]
        },
        "enzymatically modified oil": {
            "category": "seed_oil_enzyme_processed",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["enzyme treated oil", "biotechnologically modified oil"]
        },
        "microfiltered oil": {
            "category": "seed_oil_filtered",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["ultra-filtered oil", "membrane filtered oil"]
        },
        "centrifuged oil": {
            "category": "seed_oil_separated",
            "canonical": None,
            "suppress_output": True,
            "aliases": ["mechanically separated oil", "spin separated oil"]
        },
    }
