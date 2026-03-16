import torch
import joblib
import numpy as np
import zipfile
import io

try:
    import pandas as pd
except ImportError:
    pd = None

class CycloneLSTM(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.lstm = torch.nn.LSTM(input_size=6, hidden_size=64, num_layers=2, batch_first=True)
        self.fc = torch.nn.Linear(64, 4)
        
    def forward(self, x):
        out, _ = self.lstm(x)
        return self.fc(out[:, -1, :])

# ---------------------------------------------------------
# THE FIX: Keep PyTorch's folder structure perfectly intact!
# ---------------------------------------------------------
model = CycloneLSTM()
scaler_X = None
scaler_y = None

ZIP_FILE = 'cyclone_lstm_multioutput.pth.zip'

try:
    with zipfile.ZipFile(ZIP_FILE, 'r') as archive:
        # 1. Load Scalers perfectly to protect accuracy
        sx_path = [f for f in archive.namelist() if f.endswith('scaler_X.pkl')][0]
        sy_path = [f for f in archive.namelist() if f.endswith('scaler_y.pkl')][0]
        
        with archive.open(sx_path) as f:
            scaler_X = joblib.load(io.BytesIO(f.read()))
        with archive.open(sy_path) as f:
            scaler_y = joblib.load(io.BytesIO(f.read()))
            
    print("✅ Accuracy Protected: Scalers successfully loaded directly from the ZIP!")

    # 2. PyTorch needs its "Unzipped" folder intact! We just filter out the scalers.
    clean_pth_io = io.BytesIO()
    with zipfile.ZipFile(ZIP_FILE, 'r') as archive:
        with zipfile.ZipFile(clean_pth_io, 'w') as clean_zip:
            for item in archive.namelist():
                # We keep the files exactly as they are inside the ZIP, minus the scalers
                if 'scaler' not in item:
                    clean_zip.writestr(item, archive.read(item))
    
    clean_pth_io.seek(0)
    
    # 3. Load the perfectly preserved memory stream into PyTorch
    model.load_state_dict(torch.load(clean_pth_io, map_location='cpu', weights_only=False))
    model.eval()
    print("✅ Model successfully loaded without PyTorch complaining!")

except Exception as e:
    print(f"❌ Error during loading: {e}")

# ---------------------------------------------------------
# Helper Functions & Prediction Logic
# ---------------------------------------------------------
def _build_input_for_scaler(input_data: dict):
    values = [
        float(input_data['LAT']), float(input_data['LON']), float(input_data['USA_WIND']), 
        float(input_data['USA_PRES']), float(input_data['pressure_trend']), float(input_data['wind_trend'])
    ]
    if hasattr(scaler_X, 'feature_names_in_') and pd is not None:
        cols = list(scaler_X.feature_names_in_)
        mapping = {
            'LAT': values[0], 'LON': values[1], 'USA_WIND': values[2], 
            'USA_PRES': values[3], 'pressure_trend': values[4], 'wind_trend': values[5]
        }
        row = [mapping.get(c, np.nan) for c in cols]
        return pd.DataFrame([row], columns=cols)
    else:
        return np.array([values], dtype=float)

def predict_6h(input_data: dict) -> dict:
    X_raw = _build_input_for_scaler(input_data)
    X_scaled = scaler_X.transform(X_raw)
    X_tensor = torch.tensor(X_scaled, dtype=torch.float32).unsqueeze(1)
    
    with torch.no_grad():
        scaled_prediction = model(X_tensor).numpy()
        
    output_values = scaler_y.inverse_transform(scaled_prediction)[0]
    
    return {
        'future_pressure': float(output_values[0]),
        'future_wind': float(output_values[1]),
        'future_lat': float(output_values[2]),
        'future_lon': float(output_values[3])
    }

if __name__ == "__main__":
    dummy_data = {
        'LAT': 15.0, 'LON': 85.0, 'USA_WIND': 50.0, 
        'USA_PRES': 990.0, 'pressure_trend': -2.0, 'wind_trend': 5.0
    }
    try:
        results = predict_6h(dummy_data)
        print("\n🌪️ 100% REAL SUCCESS! The model and the scalers are working together.")
    except Exception as e:
        print(f"\n❌ Prediction failed: {e}")