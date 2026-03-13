import os                                                                                               #why-: we have to create file path location 
import pickle                                                                                           #used to deserialize
from functools import lru_cache                                                                         #lru_cache-: 

from django.conf import settings

@lru_cache(maxsize=1)
def load_bundle():
    pkl_path = os.path.join(settings.BASE_DIR, 'recommender','ml','crop_recommendation_RF.pkl')
    
    with open(pkl_path,'rb') as f:                                                                      #wb:-  binary read mode
        bundle = pickle.load(f)                                                                         #b- bundle we have get using this that we have created in our csv file

                                                                                                        #we have to check all is get right or not
    assert "model" in bundle and "feature_cols" in bundle, "Invalid model bundle structure."
    return bundle

def predict_one(feature_dict):

    bundle = load_bundle()

    model = bundle["model"]
    order = bundle["feature_cols"]   #['N', 'P','K','temperature','humidity','ph','rainfall']
                                                                                                        #when ever we have to give data to the models we have give in two dimention format
    x = [[float(feature_dict[c]) for c in order]]
    pred = model.predict(x)[0]
    return pred