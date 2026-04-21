import torch
import torch.nn as nn


class MyModel(nn.Module):
    def __init__(self, in_channels, out_features):
        super().__init__()

        self.in_channels = in_channels
        self.out_features = out_features

    
        def conv_block(in_channels, out_channels, kernel_size, stride, padding = 1):
            return nn.Sequential(         
                nn.Conv2d(in_channels=in_channels, out_channels=out_channels, kernel_size=kernel_size, stride=stride, padding=padding, bias=True),
                nn.BatchNorm2d(out_channels),
                nn.LeakyReLU(0.01),
                nn.Dropout2d(0.2)
            )
        
        self.convs = nn.Sequential(
            conv_block(in_channels=self.in_channels, out_channels=32, kernel_size=3, stride=2),
            conv_block(in_channels = 32, out_channels=64, kernel_size=3, stride=2),
            conv_block(in_channels=64, out_channels=128, kernel_size=3, stride=2),
            conv_block(in_channels=128, out_channels=256, kernel_size=3, stride=2),
            conv_block(in_channels=256, out_channels=256, kernel_size=3, stride=2)
        )

        self.avg_pooling = nn.AdaptiveAvgPool2d((1, 1))
       

        # Linear-Layer für output
        self.out_layer = nn.Linear(in_features=256, out_features=self.out_features, bias=False)
        

    def forward(self, x):

        # Convolution-Layers
        x = self.convs(x)
        
        # Ermöglicht variablen Img-Size als Input und nimmt Dim 3 und 4 aus dem Tensor
        x = self.avg_pooling(x)

        # Flattening über alle Dimensionen AB Channels == Batch-Dim bleibt unberührt
        x = torch.flatten(x, 1)

        # Simpler outputlayer
        x = self.out_layer(x)

        return x


