package com.financial.common.config;

import lombok.Getter;
import lombok.Setter;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Getter
@Setter
@Configuration
@ConfigurationProperties(prefix = "app.supabase")
public class SupabaseProperties {

    private String url;
    private String key;
    private String bucket = "financial-statements";

    public boolean isConfigured() {
        return url != null && !url.isBlank() && key != null && !key.isBlank();
    }
}
