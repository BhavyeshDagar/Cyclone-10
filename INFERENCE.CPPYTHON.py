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
        # Extract the output from the last timestep
        return self.fc(out[:, -1, :])

# ---------------------------------------------------------
# 1. Initialize Model & Load Weights Dynamically from ZIP
# ---------------------------------------------------------
model = CycloneLSTM()

try:
    with zipfile.ZipFile('cyclone_lstm_multioutput.pth.zip', 'r') as archive:
        # Automatically grab the exact name of the file hidden inside the zip
        actual_internal_name = archive.namelist()[0] 
        
        # Open that exact file
        with archive.open(actual_internal_name) as pth_file:
            pth_bytes = io.BytesIO(pth_file.read())
            model.load_state_dict(torch.load(pth_bytes, map_location='cpu', weights_only=True))
    
    model.eval()
    print("✅ Model successfully loaded from ZIP!")
except Exception as e:
    print(f"❌ Error loading model: {e}")

# ---------------------------------------------------------
# 2. Load Scalers
# ---------------------------------------------------------
try:
    scaler_X = joblib.load('scaler_X.pkl')
    scaler_y = joblib.load('scaler_y.pkl') 
    print("✅ Scalers successfully loaded!")
except Exception as e:
    print(f"❌ Error loading scalers: {e}")

# ---------------------------------------------------------
# 3. Helper Functions & Prediction Logic
# ---------------------------------------------------------
def _build_input_for_scaler(input_data: dict):
    """Return input in the exact format the scaler expects."""
    values = [
        float(input_data['LAT']), 
        float(input_data['LON']), 
        float(input_data['USA_WIND']), 
        float(input_data['USA_PRES']), 
        float(input_data['pressure_trend']), 
        float(input_data['wind_trend'])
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
    """Predict 6-hour ahead pressure, wind, and coordinates."""
    # Scale input
    X_raw = _build_input_for_scaler(input_data)
    X_scaled = scaler_X.transform(X_raw)
    
    # Convert to Tensor & add sequence dimension
    X_tensor = torch.tensor(X_scaled, dtype=torch.float32).unsqueeze(1)
    
    # Predict
    with torch.no_grad():
        scaled_prediction = model(X_tensor).numpy()
        
    # Inverse transform
    output_values = scaler_y.inverse_transform(scaled_prediction)[0]
    
    return {
        'future_pressure': float(output_values[0]),
        'future_wind': float(output_values[1]),
        'future_lat': float(output_values[2]),
        'future_lon': float(output_values[3])
    }

# ---------------------------------------------------------
# 4. Quick Test (Only runs if you execute this file directly)
# ---------------------------------------------------------
if __name__ == "__main__":
    print("\nRunning a test prediction with dummy cyclone data...")
    dummy_data = {
        'LAT': 15.0, 
        'LON': 85.0, 
        'USA_WIND': 50.0, 
        'USA_PRES': 990.0, 
        'pressure_trend': -2.0, 
        'wind_trend': 5.0
    }
    
    try:
        results = predict_6h(dummy_data)
        print("\n🌪️ Prediction successful! Here are the 6-hour forecasts:")
        for key, value in results.items():
            print(f"  - {key}: {value:.2f}")
    except Exception as e:
        print(f"\n❌ Prediction failed: {e}")